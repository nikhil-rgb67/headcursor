from __future__ import annotations

import argparse

from . import __version__
from .config import ACTIONS, GESTURES, config_path, load, save
from .controller import Controller
from .output import make_output
from .sources import make_source

BANNER = """HeadCursor {ver}  -  source: {src}
  Turn your head to move the pointer.
  Nod: {nod}   Shake: {shake}   (change in {cfgp})
  Hotkeys:  Ctrl+Alt+T pause/resume   Ctrl+Alt+S scroll mode   Ctrl+Alt+C recenter
            Ctrl+Alt+D drag lock      Ctrl+Alt+Q quit          (Ctrl+C in this window also quits)
"""


def build_parser():
    p = argparse.ArgumentParser(prog="headcursor", description="Control the mouse with your head.")
    p.add_argument("--source", choices=["webcam", "udp", "sim"], help="head-tracking input")
    p.add_argument("--camera", type=int, help="webcam index (default 0)")
    p.add_argument("--preview", action="store_true", help="show the webcam preview window")
    p.add_argument("--udp-host", help="bind address for UDP input (default 127.0.0.1)")
    p.add_argument("--udp-port", type=int, help="UDP port (default 4242, opentrack format)")
    p.add_argument("--sensitivity", type=float, help="pixels per degree of head turn")
    p.add_argument("--dwell", type=float, metavar="SECONDS", help="click after resting this long (0 = off)")
    p.add_argument("--invert-x", action="store_true")
    p.add_argument("--invert-y", action="store_true")
    p.add_argument("--nod-action", choices=ACTIONS)
    p.add_argument("--shake-action", choices=ACTIONS)
    p.add_argument("--no-beep", action="store_true")
    p.add_argument("--dry-run", action="store_true", help="print actions instead of moving the real pointer")
    p.add_argument("--save-config", action="store_true", help="write the current settings to the config file and exit")
    p.add_argument("--version", action="version", version=__version__)
    return p


def apply_args(cfg, a):
    if a.source: cfg.source = a.source
    if a.camera is not None: cfg.camera_index = a.camera
    if a.preview: cfg.preview = True
    if a.udp_host: cfg.udp_host = a.udp_host
    if a.udp_port: cfg.udp_port = a.udp_port
    if a.sensitivity: cfg.sensitivity = a.sensitivity
    if a.dwell is not None: cfg.dwell_seconds = a.dwell
    if a.invert_x: cfg.invert_x = True
    if a.invert_y: cfg.invert_y = True
    if a.nod_action: cfg.gestures["nod"] = a.nod_action
    if a.shake_action: cfg.gestures["shake"] = a.shake_action
    if a.no_beep: cfg.beep = False
    return cfg


def main(argv=None):
    args = build_parser().parse_args(argv)
    cfg = apply_args(load(), args)
    if args.save_config:
        print("Saved", save(cfg))
        return
    out = make_output(args.dry_run)
    if hasattr(out, "beep_enabled"):
        out.beep_enabled = cfg.beep
    source = make_source(cfg)
    ctrl = Controller(cfg, source, out)
    source.start()
    print(BANNER.format(ver=__version__, src=cfg.source, nod=cfg.gestures["nod"],
                        shake=cfg.gestures["shake"], cfgp=config_path()))
    try:
        ctrl.run()
    except KeyboardInterrupt:
        pass
    finally:
        ctrl.shutdown()
        print("Bye.")


if __name__ == "__main__":
    main()
