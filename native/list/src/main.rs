//! Asks a Plex server for all titles of a library and prints what the sync compares, one line per title.
//!
//! stdin:  host:port, then the path with its query, then one HTTP header per line
//! stdout: ratingKey <tab> viewCount <tab> viewOffset <tab> lastViewedAt <tab> userRating <tab> duration
//!
//! In Python the same work holds the lock that every add-on in Kodi waits for. Anything unexpected ends with an error and
//! PlexKodiConnect then does it its old way: a list that is not complete must never be taken for the whole library.

use std::io::{self, BufWriter, Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::Duration;

// the server works on one list after the other: more at a time only wait longer
const CHUNK: usize = 1000;
const THREADS: usize = 2;
const FIELDS: [&str; 6] = ["ratingKey", "viewCount", "viewOffset", "lastViewedAt", "userRating", "duration"];

fn wrong(what: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, what)
}

fn find(data: &[u8], what: &[u8], from: usize) -> Option<usize> {
    data.get(from..)?.windows(what.len()).position(|w| w == what).map(|p| p + from)
}

/// Body of an HTTP answer that was read to its end.
fn body(answer: Vec<u8>) -> io::Result<Vec<u8>> {
    let end = find(&answer, b"\r\n\r\n", 0).ok_or_else(|| wrong("no HTTP answer"))?;
    let head = String::from_utf8_lossy(&answer[..end]).to_ascii_lowercase();
    if head.split_whitespace().nth(1) != Some("200") {
        return Err(wrong(head.lines().next().unwrap_or("")));
    }
    let data = &answer[end + 4..];
    let value = |name: &str| head.lines().find_map(|l| l.strip_prefix(name)).map(|v| v.trim().to_string());
    if value("transfer-encoding:").is_some_and(|v| v.contains("chunked")) {
        let (mut out, mut at) = (Vec::with_capacity(data.len()), 0);
        loop {
            let line = find(data, b"\r\n", at).ok_or_else(|| wrong("chunk"))?;
            let size = String::from_utf8_lossy(&data[at..line]);
            let size = usize::from_str_radix(size.split(';').next().unwrap_or("").trim(), 16).map_err(|_| wrong("chunk size"))?;
            if size == 0 {
                return Ok(out);
            }
            out.extend_from_slice(data.get(line + 2..line + 2 + size).ok_or_else(|| wrong("chunk is cut off"))?);
            at = line + 2 + size + 2;
        }
    }
    if let Some(length) = value("content-length:") {
        if length.parse::<usize>().ok() != Some(data.len()) {
            return Err(wrong("answer is cut off"));
        }
    }
    Ok(data.to_vec())
}

struct Server<'a> {
    address: &'a str,
    path: &'a str,
    headers: String,
}

impl Server<'_> {
    fn chunk(&self, start: usize) -> io::Result<Vec<u8>> {
        let target = self.address.to_socket_addrs()?.next().ok_or_else(|| wrong("address"))?;
        let mut stream = TcpStream::connect_timeout(&target, Duration::from_secs(5))?;
        stream.set_read_timeout(Some(Duration::from_secs(60)))?;
        write!(
            stream,
            "GET {}&X-Plex-Container-Start={start}&X-Plex-Container-Size={CHUNK} HTTP/1.1\r\nHost: {}\r\n{}Connection: close\r\n\r\n",
            self.path, self.address, self.headers
        )?;
        let mut answer = Vec::with_capacity(1 << 20);
        stream.read_to_end(&mut answer)?;
        body(answer)
    }
}

/// Value of an attribute inside a tag. Attributes hold no raw quotes in XML.
fn attribute<'a>(tag: &'a [u8], name: &str) -> &'a [u8] {
    let mut at = 0;
    while let Some(found) = find(tag, name.as_bytes(), at) {
        let after = found + name.len();
        if tag[found - 1].is_ascii_whitespace() && tag[after..].starts_with(b"=\"") {
            let end = find(tag, b"\"", after + 2).unwrap_or(tag.len());
            return &tag[after + 2..end];
        }
        at = after;
    }
    b""
}

/// From '<' to the '>' that ends the tag; a '>' inside quotes does not count.
fn tag_end(data: &[u8], start: usize) -> io::Result<usize> {
    let mut quoted = false;
    for (i, b) in data[start..].iter().enumerate() {
        match b {
            b'"' => quoted = !quoted,
            b'>' if !quoted => return Ok(start + i),
            _ => {}
        }
    }
    Err(wrong("tag is cut off"))
}

/// (totalSize, number of titles, their lines)
fn titles(xml: &[u8]) -> io::Result<(usize, usize, Vec<u8>)> {
    let start = find(xml, b"<MediaContainer", 0).ok_or_else(|| wrong("no MediaContainer"))?;
    let mut at = tag_end(xml, start)?;
    let total = std::str::from_utf8(attribute(&xml[start..at], "totalSize")).ok().and_then(|v| v.parse().ok());
    let total = total.ok_or_else(|| wrong("no totalSize"))?;
    let (mut count, mut out) = (0, Vec::with_capacity(CHUNK * 40));
    while let Some(open) = xml[at..].iter().position(|b| *b == b'<').map(|p| p + at) {
        at = tag_end(xml, open)?;
        let tag = &xml[open..at];
        if !(tag.starts_with(b"<Video ") || tag.starts_with(b"<Directory ")) {
            continue;
        }
        if attribute(tag, "ratingKey").is_empty() {
            return Err(wrong("title without ratingKey"));
        }
        for (i, field) in FIELDS.iter().enumerate() {
            if i > 0 {
                out.push(b'\t');
            }
            out.extend_from_slice(attribute(tag, field));
        }
        out.push(b'\n');
        count += 1;
    }
    Ok((total, count, out))
}

fn main() -> io::Result<()> {
    let mut input = String::new();
    io::stdin().read_to_string(&mut input)?;
    let mut lines = input.lines();
    let (address, path) = (lines.next().unwrap_or(""), lines.next().unwrap_or(""));
    let server = Server { address, path, headers: lines.map(|l| format!("{l}\r\n")).collect() };

    let (total, mut count, first) = titles(&server.chunk(0)?)?;
    let chunks = total.div_ceil(CHUNK);
    let next = AtomicUsize::new(1);
    let mut parts = vec![(0, first)];
    let done: Vec<io::Result<Vec<(usize, usize, Vec<u8>)>>> = std::thread::scope(|scope| {
        let work = || {
            let mut mine = Vec::new();
            loop {
                let i = next.fetch_add(1, Ordering::Relaxed);
                if i >= chunks {
                    return Ok(mine);
                }
                let (_, n, text) = titles(&server.chunk(i * CHUNK)?)?;
                mine.push((i, n, text));
            }
        };
        let threads: Vec<_> = (0..THREADS.min(chunks.saturating_sub(1))).map(|_| scope.spawn(work)).collect();
        threads.into_iter().map(|t| t.join().unwrap_or_else(|_| Err(wrong("thread")))).collect()
    });
    for result in done {
        for (i, n, text) in result? {
            count += n;
            parts.push((i, text));
        }
    }
    if count != total {
        return Err(wrong(&format!("{count} of {total} titles")));
    }
    parts.sort_by_key(|p| p.0);
    let mut out = BufWriter::new(io::stdout().lock());
    for (_, text) in parts {
        out.write_all(&text)?;
    }
    out.flush()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_the_values_of_titles_only() {
        let xml = br#"<?xml version="1.0"?><MediaContainer size="2" totalSize="7">
<Video ratingKey="5" title="a &gt; b > c" viewCount="2" lastViewedAt="99" duration="1000"><Media duration="7" /><Genre ratingKey="8" /></Video>
<Directory  parentRatingKey="1" ratingKey="6" userRating="8.0" skipCount="1"/></MediaContainer>"#;
        let (total, count, text) = titles(xml).unwrap();
        assert_eq!((total, count), (7, 2));
        assert_eq!(String::from_utf8(text).unwrap(), "5\t2\t\t99\t\t1000\n6\t\t\t\t8.0\t\n");
    }

    #[test]
    fn a_cut_off_answer_is_an_error() {
        assert!(body(b"HTTP/1.1 200 OK\r\nContent-Length: 9\r\n\r\nabc".to_vec()).is_err());
        assert!(body(b"HTTP/1.1 503 Busy\r\n\r\n".to_vec()).is_err());
        assert!(titles(b"<MediaContainer totalSize=\"1\"><Video ratingKey=\"5").is_err());
        assert_eq!(body(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n3\r\nabc\r\n2\r\nde\r\n0\r\n\r\n".to_vec()).unwrap(), b"abcde");
    }
}
