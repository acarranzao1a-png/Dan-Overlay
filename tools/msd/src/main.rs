//! msd -- MinaCalc MSD (minacalc-rs 0.2.x) as a stdin/stdout JSON filter.
//!
//! Rebuilt source of `tools/bin/msd.exe`, the MinaCalc the engine consumes.
//! The original source was never committed; this reproduces its contract and
//! its output byte for byte (checked with tools/compat/msd_parity.py), so the
//! same numbers can be built for Linux.
//!
//!   stdin : [{"notes": 9, "time": 1.234}, ...]   time in seconds, already rated
//!   stdout: {"overall": 27.2, "stream": ..., "technical": ...}   (f32, rate 1.0)
//!   errors: "Error: <debug>" on stderr, exit code 1

use std::io::{self, Read};

use minacalc_rs::{Calc, Note};
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
struct InputNote {
    notes: u32,
    time: f32,
}

#[derive(Serialize)]
struct Output {
    overall: f32,
    stream: f32,
    jumpstream: f32,
    handstream: f32,
    stamina: f32,
    jackspeed: f32,
    chordjack: f32,
    technical: f32,
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut raw = String::new();
    io::stdin().read_to_string(&mut raw)?;
    let rows: Vec<InputNote> = serde_json::from_str(&raw)?;
    let notes: Vec<Note> = rows
        .iter()
        .map(|r| Note { notes: r.notes, row_time: r.time })
        .collect();

    let calc = Calc::new()?;
    let all = calc.calc_msd(&notes)?;
    // msds[] covers rates 0.7 .. 2.0 in steps of 0.1; index 3 is rate 1.0.
    let s = all.msds[3];

    let out = Output {
        overall: s.overall,
        stream: s.stream,
        jumpstream: s.jumpstream,
        handstream: s.handstream,
        stamina: s.stamina,
        jackspeed: s.jackspeed,
        chordjack: s.chordjack,
        technical: s.technical,
    };
    println!("{}", serde_json::to_string(&out)?);
    Ok(())
}
