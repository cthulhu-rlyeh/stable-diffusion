"""Command-line front end to the same generator the MCP server uses.

    sd "a red fox in snow" -W 1536 -H 1024 --count 2
    sd --status
"""

import argparse
import sys

from . import client


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="sd", description="Generate images locally with Qwen-Image-2.1.")
    p.add_argument("prompt", nargs="?", help="what to draw")
    p.add_argument("-n", "--negative", default="", help="negative prompt")
    p.add_argument("-W", "--width", type=int, default=client.DEFAULT_SIZE)
    p.add_argument("-H", "--height", type=int, default=client.DEFAULT_SIZE)
    p.add_argument("--steps", type=int, default=client.DEFAULT_STEPS)
    p.add_argument("--cfg", type=float, default=client.DEFAULT_CFG, help="cfg scale")
    p.add_argument("-s", "--seed", type=int, default=None, help="omit for random")
    p.add_argument("-c", "--count", type=int, default=1, help="1-4, consecutive seeds")
    p.add_argument("-i", "--image", help="starting image (img2img)")
    p.add_argument("-r", "--ref", action="append", dest="reference_image", help="edit this image following the prompt; repeat for several references")
    p.add_argument("--strength", type=float, default=client.DEFAULT_STRENGTH, help="img2img strength 0-1")
    p.add_argument("-l", "--lora", action="append", dest="loras", help="NAME or NAME:WEIGHT; repeatable")
    p.add_argument("--list-loras", action="store_true", help="list available LoRAs, then exit")
    p.add_argument("--status", action="store_true", help="check binary and model files, then exit")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.status:
        print(client.status())
        return 0
    if args.list_loras:
        print("\n".join(client.list_loras()) or f"no LoRAs in {client.lora_dir()}")
        return 0
    if not args.prompt:
        parser.error("a prompt is required")
    if not 1 <= args.count <= 4:
        parser.error("count must be between 1 and 4")
    try:
        base = client.safe_seed(args.seed, args.count, args.image, *(args.reference_image or []))
        if base != args.seed:
            print(f"seed changed to {base}: {args.seed} matches the source image", flush=True)
        for i in range(args.count):
            seed = None if base is None else base + i
            report: list[str] = []
            png, used = client.generate(
                args.prompt, args.negative, args.width, args.height, args.steps, args.cfg, seed,
                args.image, args.strength, args.reference_image, args.loras, report,
            )
            print(f"{client.save(png, args.prompt, used)} (seed {used})", flush=True)
            for line in report:
                print(line, flush=True)
    except client.SDError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
