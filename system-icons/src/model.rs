// SPDX-License-Identifier: AGPL-3.0-only
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Name(pub [u8; 64]);
impl Name {
    pub const EMPTY: Self = Self([0; 64]);
    pub fn new(bytes: &[u8]) -> Option<Self> {
        if bytes.is_empty()
            || bytes.len() > 63
            || bytes[0] == b'.'
            || core::str::from_utf8(bytes).is_err()
            || bytes
                .iter()
                .any(|b| *b < 32 || *b == 127 || b"/\\:".contains(b))
        {
            return None;
        }
        let mut out = Self::EMPTY;
        out.0[..bytes.len()].copy_from_slice(bytes);
        Some(out)
    }
    pub fn bytes(&self) -> &[u8] {
        &self.0[..self.0.iter().position(|b| *b == 0).unwrap_or(64)]
    }
    pub fn empty(self) -> bool {
        self.0[0] == 0
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Action {
    Select(Name),
    Arm,
    Delete(Name),
}
pub struct Selection {
    pub desired: Name,
    pub armed: Name,
}
impl Selection {
    pub const fn new() -> Self {
        Self {
            desired: Name::EMPTY,
            armed: Name::EMPTY,
        }
    }
    pub fn click(&mut self, name: Name) -> Action {
        if name.empty() || self.desired != name {
            self.desired = name;
            self.armed = Name::EMPTY;
            Action::Select(name)
        } else if self.armed == name {
            self.armed = Name::EMPTY;
            self.desired = Name::EMPTY;
            Action::Delete(name)
        } else {
            self.armed = name;
            Action::Arm
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn deletion_needs_selection_then_two_more_clicks() {
        let a = Name::new("极光".as_bytes()).unwrap();
        let b = Name::new(b"B").unwrap();
        let mut s = Selection::new();
        assert_eq!(s.click(a), Action::Select(a));
        assert_eq!(s.click(a), Action::Arm);
        assert_eq!(s.click(b), Action::Select(b));
        assert!(s.armed.empty());
        assert_eq!(s.click(a), Action::Select(a));
        assert_eq!(s.click(a), Action::Arm);
        assert_eq!(s.click(a), Action::Delete(a));
        assert!(s.desired.empty());
        assert_eq!(s.click(Name::EMPTY), Action::Select(Name::EMPTY));
    }
    #[test]
    fn names_allow_utf8_spaces_but_never_escape_the_icon_root() {
        for x in [
            b"..".as_slice(),
            b"../x",
            b"a/b",
            b"a\\b",
            b"x:y",
            b".hidden",
            b"a\0b",
            b"\xff",
        ] {
            assert!(Name::new(x).is_none());
        }
        assert!(Name::new("图标包 A".as_bytes()).is_some());
        assert!(Name::new(&[b'a'; 63]).is_some());
        assert!(Name::new(&[b'a'; 64]).is_none());
    }
}
