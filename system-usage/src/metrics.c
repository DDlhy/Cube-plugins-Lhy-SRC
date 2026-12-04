/* SPDX-License-Identifier: AGPL-3.0-only
 * Data sources and Umem/largest-filesystem semantics adapted from
 * Chaos-Module b2dcd6b, supervisor/src/text.rs. See NOTICE.md.
 */
#include "metrics.h"

#define MAX_BYTES (UINT64_C(1) << 50)
typedef struct { const char *p; size_t n; } token;

static int space(char c) { return c==' ' || c=='\t' || c=='\r' || c=='\n'; }
static int digit(char c) { return c>='0' && c<='9'; }
static int equal(token t, const char *s) {
    size_t i=0;
    while (i<t.n && s[i] && t.p[i]==s[i]) ++i;
    return i==t.n && s[i]==0;
}
static int next(token line, size_t *at, token *out) {
    while (*at<line.n && space(line.p[*at])) ++*at;
    size_t start=*at;
    while (*at<line.n && !space(line.p[*at])) ++*at;
    out->p=line.p+start; out->n=*at-start;
    return out->n!=0;
}
/* Avoid an unresolved __aeabi_uldivmod in the freestanding ARM module. */
static uint64_t divide(uint64_t n, uint64_t d) {
    uint64_t q=0, r=0;
    if (!d) return 0;
    for (unsigned i=64; i--;) {
        r=(r<<1)|((n>>i)&1);
        if (r>=d) { r-=d; q|=UINT64_C(1)<<i; }
    }
    return q;
}
static int uint_token(token t, uint64_t *out) {
    uint64_t n=0;
    if (!t.n) return 0;
    for (size_t i=0;i<t.n;++i) {
        if (!digit(t.p[i]) || n>MAX_BYTES/10) return 0;
        n=n*10+(unsigned)(t.p[i]-'0');
        if (n>MAX_BYTES) return 0;
    }
    *out=n; return 1;
}
static int size_token(token t, uint64_t *out) {
    size_t i=0;
    while (i<t.n && digit(t.p[i])) ++i;
    uint64_t whole;
    if (!uint_token((token){t.p,i}, &whole)) return 0;
    uint32_t fraction=0, scale=1;
    if (i<t.n && t.p[i]=='.') {
        size_t start=++i;
        while (i<t.n && digit(t.p[i])) {
            if (scale>=1000000) return 0;
            fraction=fraction*10+(unsigned)(t.p[i++]-'0'); scale*=10;
        }
        if (i==start) return 0;
    }
    unsigned shift=0;
    if (i<t.n) {
        char unit=t.p[i++];
        if (unit>='a' && unit<='z') unit=(char)(unit-'a'+'A');
        if (unit=='K') shift=10;
        else if (unit=='M') shift=20;
        else if (unit=='G') shift=30;
        else if (unit=='T') shift=40;
        else if (unit!='B') return 0;
        /* The firmware emits B/K/M/G/T; accept an optional B as well. */
        if (shift && i<t.n && (t.p[i]=='B' || t.p[i]=='b')) ++i;
    }
    if (i!=t.n || whole>(MAX_BYTES>>shift)) return 0;
    uint64_t value=(whole<<shift)+divide((uint64_t)fraction<<shift,scale);
    if (value>MAX_BYTES) return 0;
    *out=value; return 1;
}
static int metric(uint64_t total, uint64_t used, usage_metric *out) {
    if (!total || total>MAX_BYTES || used>total) return 0;
    out->used=used; out->total=total;
    out->tenths=(uint32_t)divide(used*1000,total);
    out->available=1; return 1;
}

int usage_cpu(const char *line, size_t size, usage_metric *out) {
    token t={line,size}; size_t at=0; token value, extra;
    if (!next(t,&at,&value) || next(t,&at,&extra) || value.n<2) return 0;
    if (value.p[value.n-1]!='%') return 0;
    size_t i=0; uint32_t whole=0, fractional=0; int nonzero_fraction=0;
    while (i+1<value.n && digit(value.p[i])) {
        if (whole>100) return 0;
        whole=whole*10+(unsigned)(value.p[i++]-'0');
    }
    if (!i) return 0;
    if (i+1<value.n && value.p[i]=='.') {
        if (++i+1>=value.n || !digit(value.p[i])) return 0;
        fractional=(unsigned)(value.p[i++]-'0');
        nonzero_fraction=fractional!=0;
        /* Extra decimal places must be digits; display the first one. */
        while (i+1<value.n && digit(value.p[i])) {
            if (value.p[i]!='0') nonzero_fraction=1;
            ++i;
        }
    }
    if (i!=value.n-1 || whole>100 || (whole==100 && nonzero_fraction)) return 0;
    out->used=0; out->total=0;
    out->tenths=whole*10+fractional; out->available=1; return 1;
}
int usage_memory(const char *line, size_t size, usage_metric *out) {
    token t={line,size}, part; size_t at=0; uint64_t numbers[3];
    unsigned count=0; int umem=0;
    while (next(t,&at,&part)) {
        if (equal(part,"Umem") || equal(part,"Umem:")) umem=1;
        else if (count<3 && uint_token(part,&numbers[count])) ++count;
    }
    return umem && count==3 && numbers[2]<=numbers[0]
        && metric(numbers[0],numbers[1],out);
}
int usage_storage(const char *line, size_t size, usage_metric *out) {
    token t={line,size}, part; size_t at=0; uint64_t total,used,free_bytes;
    /* Consume the entire mount token: digits in mount names are not values. */
    if (!next(t,&at,&part) || !next(t,&at,&part) || !size_token(part,&total)
        || !next(t,&at,&part) || !size_token(part,&used)
        || !next(t,&at,&part) || !size_token(part,&free_bytes)
        || free_bytes>total) return 0;
    return metric(total,used,out);
}

static int parse_line(int kind, const char *line, size_t size, usage_metric *out) {
    if (kind==USAGE_CPU) return usage_cpu(line,size,out);
    if (kind==USAGE_MEMORY) return usage_memory(line,size,out);
    return usage_storage(line,size,out);
}
static void scan(int kind, const char *path, usage_metric *out, const usage_io *io) {
    char chunk[128],line[256]; size_t length=0; unsigned budget=8192;
    usage_metric best={0}, candidate={0}; int good=1;
    int fd=io->open(path);
    if (fd<0) return;
    for (;;) {
        int n=io->read(fd,chunk,sizeof(chunk));
        if (n<0 || n>(int)sizeof(chunk)) { good=0; break; }
        if (!n) {
            if (length && parse_line(kind,line,length,&candidate)
                && (!best.available || (kind==USAGE_STORAGE && candidate.total>best.total)))
                best=candidate;
            break;
        }
        if ((unsigned)n>budget) { good=0; break; }
        budget-=(unsigned)n;
        for (int i=0;i<n;++i) {
            if (chunk[i]=='\n' || chunk[i]=='\r') {
                if (length && parse_line(kind,line,length,&candidate)
                    && (!best.available || (kind==USAGE_STORAGE && candidate.total>best.total)))
                    best=candidate;
                length=0;
            } else if (length<sizeof(line)) line[length++]=chunk[i];
            else { good=0; break; }
        }
        if (!good) break;
    }
    if (io->close(fd)<0) good=0;
    if (good && best.available) *out=best;
}
void usage_collect(usage_metric out[USAGE_COUNT], const usage_io *io) {
    static const char *const paths[]={"/proc/cpuload","/proc/meminfo","/proc/fs/usage"};
    for (int i=0;i<USAGE_COUNT;++i) {
        out[i]=(usage_metric){0}; scan(i,paths[i],&out[i],io);
    }
}

typedef struct { char *p; size_t at,cap; } writer;
static void put(writer *w, char c) { if (w->at+1<w->cap) w->p[w->at++]=c; }
static void text(writer *w, const char *s) { while (*s) put(w,*s++); }
static void number(writer *w, uint32_t n) {
    char reverse[10]; unsigned count=0;
    do { reverse[count++]=(char)('0'+n%10); n/=10; } while (n);
    while (count) put(w,reverse[--count]);
}
static void bytes(writer *w, uint64_t n) {
    static const char *const units[]={"B","KB","MB","GB","TB"};
    unsigned unit=0,shift=0;
    while (unit<4 && (n>>shift)>=1024) { ++unit; shift+=10; }
    number(w,(uint32_t)(n>>shift));
    if (unit>=2) {
        put(w,'.'); number(w,(uint32_t)(((n&((UINT64_C(1)<<shift)-1))*10)>>shift));
    }
    text(w,units[unit]);
}
void usage_format(const usage_metric *m, int kind, char *out, size_t capacity) {
    if (!capacity) return;
    writer w={out,0,capacity};
    if (!m->available) text(&w,"暂不可用");
    else {
        if (kind!=USAGE_CPU) { bytes(&w,m->used); put(&w,'/'); bytes(&w,m->total); put(&w,'\n'); }
        number(&w,m->tenths/10); put(&w,'.'); number(&w,m->tenths%10); put(&w,'%');
    }
    out[w.at]=0;
}
