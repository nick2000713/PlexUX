//! All titles of one kind in one text, a line each: " folded title\n". One memmem pass finds every candidate.
//! The Python class Titles in resources/lib/search.py does the same where this program can't run; keep them alike.
use memchr::{memchr, memmem};
use unicode_normalization::{char::is_combining_mark, UnicodeNormalization};

/// Lower case, without accents and punctuation: "Amélie" -> "amelie", "Schindler's" -> "schindlers".
pub fn fold(text: &str, out: &mut String) {
    let start = out.len();
    let mut push = |c: char| {
        if c.is_ascii_lowercase() || c.is_ascii_digit() {
            out.push(c)
        } else if out.len() > start && !out.ends_with(' ') {
            out.push(' ')
        }
    };
    if text.is_ascii() {
        for b in text.bytes() {
            match b {
                b'\'' => {}
                b'&' => " and ".chars().for_each(&mut push),
                _ => push(b.to_ascii_lowercase() as char),
            }
        }
    } else {
        for c in text.chars().flat_map(char::to_lowercase) {
            match c {
                '\'' | '’' => {}
                '&' => " and ".chars().for_each(&mut push),
                'ß' => "ss".chars().for_each(&mut push),
                'æ' => "ae".chars().for_each(&mut push),
                'œ' => "oe".chars().for_each(&mut push),
                'þ' => "th".chars().for_each(&mut push),
                'ø' => push('o'),
                'ð' => push('d'),
                'ł' => push('l'),
                c => std::iter::once(c).nfkd().filter(|d| !is_combining_mark(*d)).for_each(&mut push),
            }
        }
    }
    while out.len() > start && out.ends_with(' ') {
        out.pop();
    }
}

#[derive(Default)]
struct Lines {
    text: String,
    starts: Vec<u32>, // 32 bit: 4 GB of titles is enough, and it halves the table
}

impl Lines {
    fn begin(&mut self) {
        if self.text.is_empty() {
            self.text.push('\n');
        }
        self.starts.push(self.text.len() as u32);
        self.text.push(' ');
    }

    /// Lines that contain the needle, each once.
    fn hits(&self, needle: &str, cap: usize) -> Vec<usize> {
        let (bytes, finder) = (self.text.as_bytes(), memmem::Finder::new(needle));
        let skip = usize::from(needle.starts_with('\n'));
        let (mut at, mut out) = (0, Vec::new());
        while out.len() < cap {
            let Some(p) = finder.find(&bytes[at..]).map(|p| p + at) else { break };
            out.push(self.starts.partition_point(|s| *s as usize <= p + skip) - 1);
            match memchr(b'\n', &bytes[p + 1..]) {
                Some(next) => at = p + 1 + next,
                None => break,
            }
        }
        out
    }

    fn line(&self, n: usize) -> &str {
        let rest = &self.text[self.starts[n] as usize..];
        &rest[..memchr(b'\n', rest.as_bytes()).unwrap_or(rest.len())]
    }
}

#[derive(Default)]
pub struct Titles {
    ids: Vec<i64>,
    lines: Lines,
    tight: Lines, // the same without spaces: "spiderman" -> Spider-Man
}

impl Titles {
    pub fn add(&mut self, id: i64, name: &str) {
        self.ids.push(id);
        self.lines.begin();
        let from = self.lines.text.len();
        fold(name, &mut self.lines.text);
        self.tight.begin();
        self.tight.text.extend(self.lines.text[from..].split(' '));
        self.lines.text.push('\n');
        self.tight.text.push('\n');
    }

    /// Give back what growing left over.
    pub fn finish(&mut self) {
        self.ids.shrink_to_fit();
        for lines in [&mut self.lines, &mut self.tight] {
            lines.text.shrink_to_fit();
            lines.starts.shrink_to_fit();
        }
    }

    pub fn len(&self) -> usize {
        self.ids.len()
    }

    fn take(&self, found: &mut Vec<i64>, lines: impl IntoIterator<Item = usize>, by_length: bool, limit: usize) -> bool {
        let mut fresh: Vec<_> = lines
            .into_iter()
            .map(|n| (n, self.lines.line(n)))
            .map(|(n, line)| (if by_length { line.len() } else { 0 }, line, n))
            .collect();
        fresh.sort_unstable();
        for (_, _, n) in fresh {
            if found.len() >= limit {
                break;
            }
            if !found.contains(&self.ids[n]) {
                found.push(self.ids[n]);
            }
        }
        found.len() >= limit
    }

    /// Ids, best first: the title itself, titles starting with the term, with a word starting with it, with all
    /// words, and from three letters on titles that contain it anywhere.
    pub fn find(&self, term: &str, limit: usize) -> Vec<i64> {
        let words: Vec<&str> = term.split(' ').filter(|w| !w.is_empty()).collect();
        let mut found = Vec::new();
        let Some(longest) = words.iter().rev().max_by_key(|w| w.len()) else { return found };
        let (joined, all) = (words.join(" "), &self.lines);
        if self.take(&mut found, all.hits(&format!("\n {joined}\n"), 600), false, limit)
            || self.take(&mut found, all.hits(&format!("\n {joined}"), 3000), true, limit)
            || self.take(&mut found, all.hits(&format!(" {joined}"), 600), false, limit)
        {
            return found;
        }
        if words.len() > 1 {
            let starts: Vec<String> = words.iter().map(|w| format!(" {w}")).collect();
            let hits = all.hits(&format!(" {longest}"), 3000).into_iter();
            if self.take(&mut found, hits.filter(|n| starts.iter().all(|w| all.line(*n).contains(w))), false, limit) {
                return found;
            }
        }
        if joined.len() < 3 {
            return found;
        }
        let hits = all.hits(longest, 3000).into_iter();
        self.take(&mut found, hits.filter(|n| words.iter().all(|w| all.line(*n).contains(w))), false, limit);
        if found.is_empty() {
            let joined = joined.replace(' ', "");
            let from_a_word = |n: &usize| {
                let parts: Vec<&str> = all.line(*n).split_whitespace().collect();
                (0..parts.len()).any(|i| parts[i..].concat().starts_with(&joined))
            };
            self.take(&mut found, self.tight.hits(&joined, 600).into_iter().filter(from_a_word), false, limit);
        }
        found
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn titles(names: &[&str]) -> Titles {
        let mut t = Titles::default();
        names.iter().enumerate().for_each(|(i, n)| t.add(i as i64, n));
        t
    }

    fn folded(text: &str) -> String {
        let mut out = String::new();
        fold(text, &mut out);
        out
    }

    #[test]
    fn folds_accents_and_punctuation() {
        assert_eq!(folded("Die fabelhafte Welt der Amélie"), "die fabelhafte welt der amelie");
        assert_eq!(folded("Schindler's  List!"), "schindlers list");
        assert_eq!(folded("Groß & Klein"), "gross and klein");
        assert_eq!(folded("進撃の巨人"), "");
    }

    #[test]
    fn best_match_comes_first() {
        let t = titles(&["Testament", "The Mentalist", "Mental", "Men", "Mad Men", "Women"]);
        assert_eq!(t.find("men", 40), [3, 2, 4, 1, 0, 5]);
        assert_eq!(t.find("men", 2), [3, 2]);
    }

    #[test]
    fn one_or_two_letters_only_match_the_start_of_words() {
        assert_eq!(titles(&["Women", "Mad Men", "Momo"]).find("me", 40), [1]);
    }

    #[test]
    fn words_in_any_order_and_without_the_hyphen() {
        let t = titles(&["The Mentalist", "Spider-Man", "Phantom Hawk", "Tom Hanks"]);
        assert_eq!(t.find("ment the", 40), [0]);
        assert_eq!(t.find("spiderman", 40), [1]);
        assert_eq!(t.find("tom ha", 40), [3, 2]);
        assert_eq!(t.find("tomha", 40), [3]);
    }

    #[test]
    fn a_second_name_of_the_same_title_counts_once() {
        let mut t = Titles::default();
        t.add(7, "Chihiros Reise ins Zauberland");
        t.add(7, "Chihiro");
        assert_eq!(t.find("chihiro", 40), [7]);
        assert_eq!(t.find("", 40), Vec::<i64>::new());
        assert_eq!(Titles::default().find("x", 40), Vec::<i64>::new());
    }
}
