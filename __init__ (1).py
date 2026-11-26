from .base import Sample, Source


def make_source(cfg) -> Source:
    if cfg.source == "webcam":
        from .webcam import WebcamSource
        return WebcamSource(cfg)
    if cfg.source == "udp":
        from .udp import UdpSource
        return UdpSource(cfg)
    if cfg.source == "sim":
        from .sim import SimSource
        return SimSource(cfg)
    raise SystemExit(f"Unknown source '{cfg.source}' (use webcam, udp or sim)")
