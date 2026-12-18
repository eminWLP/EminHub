use std::{env, fs, path::PathBuf, process::Command};
fn logo(n: usize) -> Vec<u8> {
    let mut rgba = Vec::new();
    for y in 0..n {
        for x in 0..n {
            let mut sum = [0u32; 3];
            let mut cover = 0;
            for j in 0..4 {
                for i in 0..4 {
                    let u = (x as f32 + (i as f32 + 0.5) / 4.) * 64. / n as f32;
                    let v = (y as f32 + (j as f32 + 0.5) / 4.) * 64. / n as f32;
                    let dx = ((u - 32.).abs() - 15.).max(0.);
                    let dy = ((v - 32.).abs() - 15.).max(0.);
                    if dx * dx + dy * dy > 16. * 16. {
                        continue;
                    }
                    let t = (u + v) / 128.;
                    let bar = |top: f32, right: f32| {
                        v >= top && v < top + 8. && u >= 15. && u < right - (v - top) * 0.77
                    };
                    let color = if bar(15., 51.) || bar(28., 43.) || bar(41., 51.) {
                        [255, 255, 255]
                    } else {
                        [
                            (139. - 73. * t) as u32,
                            (114. - 67. * t) as u32,
                            (255. - 51. * t) as u32,
                        ]
                    };
                    for k in 0..3 {
                        sum[k] += color[k]
                    }
                    cover += 1;
                }
            }
            for c in sum {
                rgba.push((c / cover.max(1)) as u8)
            }
            rgba.push((cover * 255 / 16) as u8);
        }
    }
    rgba
}
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let sizes = [16usize, 20, 24, 32, 40, 48, 64, 128, 256];
    let mut ico = vec![0, 0, 1, 0, sizes.len() as u8, 0];
    let mut images = vec![];
    for n in sizes {
        let pixels = logo(n);
        if n == 32 || n == 64 {
            fs::write(out.join(format!("brand{n}.rgba")), &pixels).unwrap()
        }
        let mut bmp = Vec::new();
        for field in [
            40u32,
            n as u32,
            (2 * n) as u32,
            0x00200001,
            0,
            (4 * n * n) as u32,
            0,
            0,
            0,
            0,
        ] {
            bmp.extend(field.to_le_bytes())
        }
        for row in pixels.chunks(n * 4).rev() {
            for p in row.chunks(4) {
                bmp.extend([p[2], p[1], p[0], p[3]])
            }
        }
        bmp.resize(bmp.len() + n * n.div_ceil(32) * 4, 0);
        ico.extend([n as u8, n as u8, 0, 0, 1, 0, 32, 0]);
        ico.extend((bmp.len() as u32).to_le_bytes());
        ico.extend(((6 + 16 * sizes.len() + images.len()) as u32).to_le_bytes());
        images.extend(bmp)
    }
    ico.extend(images);
    fs::write(out.join("studio.ico"), ico).unwrap();
    fs::write(out.join("studio.rc"), "1 ICON \"studio.ico\"\n").unwrap();
    let gnu = env::var("CARGO_CFG_TARGET_ENV").unwrap() == "gnu";
    let mut cmd = if gnu {
        Command::new("windres")
    } else {
        Command::new("rc.exe")
    };
    let artifact = if gnu {
        cmd.args(["-i", "studio.rc", "-O", "coff", "-o", "studio.o"]);
        "studio.o"
    } else {
        cmd.args(["/nologo", "/fostudio.res", "studio.rc"]);
        "studio.res"
    };
    match cmd.current_dir(&out).status() {
        Ok(status) if status.success() => println!(
            "cargo:rustc-link-arg-bin=EminHub={}",
            out.join(artifact).display()
        ),
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => println!(
            "cargo:warning=Windows resource compiler unavailable. Only runtime icons enabled."
        ),
        _ => panic!("Studio icon build failed"),
    }
}
