//! `glassicon App.icon [-o App.png] [--size 1024] [--appearance light|dark|tinted] [--no-mask] [--set param=value]...`

use glassicon::{render_png, Appearance, Bundle, Options};
use std::path::PathBuf;
use std::process::ExitCode;

const USAGE: &str = "usage: glassicon <bundle.icon> [-o out.png] [--size N] [--appearance light|dark|tinted] [--no-mask] [--set param=value]...";

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("glassicon: {e}");
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    let mut input = None;
    let mut output = None;
    let mut opts = Options::default();
    while let Some(a) = args.next() {
        let mut val = |flag: &str| args.next().ok_or(format!("{flag} needs a value"));
        match a.as_str() {
            "-h" | "--help" => {
                println!("{USAGE}");
                return Ok(());
            }
            "-o" | "--output" => output = Some(PathBuf::from(val(&a)?)),
            "--size" => opts.size = val(&a)?.parse().map_err(|_| "--size takes a number of pixels")?,
            "--appearance" => {
                let v = val(&a)?;
                opts.appearance = Appearance::parse(&v).ok_or(format!("unknown appearance {v:?}"))?;
            }
            "--no-mask" => opts.mask = false,
            "--set" => {
                let v = val(&a)?;
                let (k, x) = v.split_once('=').ok_or("--set takes name=value")?;
                opts.params.set(k, x.parse().map_err(|_| format!("--set {k}: not a number"))?)?;
            }
            _ if input.is_none() && !a.starts_with('-') => input = Some(PathBuf::from(a)),
            _ => return Err(format!("unexpected argument {a:?}\n{USAGE}")),
        }
    }
    let input = input.ok_or(USAGE)?;
    let output = output.unwrap_or_else(|| input.with_extension("png"));
    let png = render_png(&Bundle::read(&input)?, &opts)?;
    std::fs::write(&output, png).map_err(|e| format!("{}: {e}", output.display()))
}
