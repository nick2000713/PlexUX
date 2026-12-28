//! Search index of PlexUX as a small process beside Kodi (started by resources/lib/search.py, ends with it).
//!
//! stdin                                      stdout
//! L <kind> <bytes>\n<id>\t<title>\n...       <number of titles>\n     replaces that kind
//! F <limit,limit,...>\t<term>\n              <id,id,...>;<ids>...\n   one list per kind, in the order they were loaded
mod titles;
use std::io::{self, BufRead, Read, Write};
use titles::{fold, Titles};

fn invalid(what: &str) -> io::Error {
    io::Error::new(io::ErrorKind::InvalidData, what)
}

fn load(data: &[u8]) -> Titles {
    let mut titles = Titles::default();
    for row in String::from_utf8_lossy(data).split('\n') {
        if let Some((id, name)) = row.split_once('\t') {
            if let Ok(id) = id.parse() {
                titles.add(id, name)
            }
        }
    }
    titles.finish();
    titles
}

fn main() -> io::Result<()> {
    let (mut input, mut output) = (io::stdin().lock(), io::stdout().lock());
    let mut kinds: Vec<(String, Titles)> = Vec::new();
    let mut line = String::new();
    while { line.clear(); input.read_line(&mut line)? } > 0 {
        let request = line.trim_end_matches('\n');
        if let Some(rest) = request.strip_prefix("L ") {
            let (kind, size) = rest.split_once(' ').ok_or_else(|| invalid("load"))?;
            let mut data = vec![0; size.parse().map_err(|_| invalid("size"))?];
            input.read_exact(&mut data)?;
            let titles = load(&data);
            writeln!(output, "{}", titles.len())?;
            match kinds.iter_mut().find(|(k, _)| k == kind) {
                Some(entry) => entry.1 = titles,
                None => kinds.push((kind.to_owned(), titles)),
            }
        } else if let Some((limits, term)) = request.strip_prefix("F ").and_then(|r| r.split_once('\t')) {
            let mut folded = String::new();
            fold(term, &mut folded);
            let limits = limits.split(',').map(|l| l.parse().unwrap_or(0));
            let lists: Vec<String> = kinds
                .iter()
                .zip(limits)
                .map(|((_, titles), limit)| match limit {
                    0 => String::new(),
                    limit => titles.find(&folded, limit).iter().map(i64::to_string).collect::<Vec<_>>().join(","),
                })
                .collect();
            writeln!(output, "{}", lists.join(";"))?;
        } else {
            return Err(invalid("request"));
        }
        output.flush()?;
    }
    Ok(())
}
