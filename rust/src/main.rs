#![forbid(unsafe_code)]

use std::env;
use std::fs;
use std::io::{self, BufReader, BufWriter, Read};
use std::process;

fn main() {
    let args: Vec<String> = env::args().skip(1).collect();
    if args.iter().any(|a| a == "--version" || a == "-V") {
        println!("pravopys-rs {}", env!("CARGO_PKG_VERSION"));
        return;
    }

    if args.iter().any(|a| a == "--worker") {
        let stdin = io::stdin();
        let stdout = io::stdout();
        let reader = BufReader::new(stdin.lock());
        let writer = BufWriter::new(stdout.lock());
        if let Err(err) = pravopys_rs::run_stdio_worker(reader, writer) {
            eprintln!("pravopys-rs worker error: {}", err);
            process::exit(1);
        }
        return;
    }

    let input = match args.first().map(String::as_str) {
        Some(path) if path != "-" => match fs::read_to_string(path) {
            Ok(content) => content,
            Err(err) => {
                eprintln!("pravopys-rs: failed to read '{}': {}", path, err);
                process::exit(1);
            }
        },
        _ => {
            let mut buf = String::new();
            if let Err(err) = io::stdin().read_to_string(&mut buf) {
                eprintln!("pravopys-rs: failed to read stdin: {}", err);
                process::exit(1);
            }
            buf
        }
    };

    println!("{}", pravopys_rs::scan_text(&input));
}
