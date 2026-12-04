/* SPDX-License-Identifier: AGPL-3.0-only
 * Freestanding copies needed for compiler-generated struct assignments. */
#include <stddef.h>
void *memcpy(void *dst, const void *src, size_t size) {
    unsigned char *d=dst; const unsigned char *s=src;
    for (size_t i=0;i<size;++i) d[i]=s[i];
    return dst;
}
void *memset(void *dst, int value, size_t size) {
    unsigned char *d=dst;
    for (size_t i=0;i<size;++i) d[i]=(unsigned char)value;
    return dst;
}
void __aeabi_memcpy(void *dst, const void *src, size_t size) { (void)memcpy(dst,src,size); }
void __aeabi_memcpy4(void *dst, const void *src, size_t size) { (void)memcpy(dst,src,size); }
void __aeabi_memcpy8(void *dst, const void *src, size_t size) { (void)memcpy(dst,src,size); }
void __aeabi_memclr(void *dst, size_t size) { (void)memset(dst,0,size); }
void __aeabi_memclr4(void *dst, size_t size) { (void)memset(dst,0,size); }
void __aeabi_memclr8(void *dst, size_t size) { (void)memset(dst,0,size); }
