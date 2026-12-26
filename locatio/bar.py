"""Which projects are worth showing: strong events, hard technical builds and well-known builders, no crypto, nothing old.

A winner must be from ``SINCE`` or later. It needs a real prize (not participation, a pool payout or a novelty
award), must not be a blockchain project, and must name enough of the
hard-engineering ``TOPICS`` in its writeup. How many depends on the event and
on whether it finished at the top or won some other prize:

    event              top finish   other prize
    ELITE                  0             1
    STRONG                 1             2
    anywhere else          2             3        (plus public code and a full writeup)

Personal projects (``sources.builders``) met their bar, followers and stars or points, when
they were collected, so here they only have to be free of crypto.

    python -m locatio.bar       # how many projects each kind of event lets through
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .schema import ROOT, Project, read_all

BUILDERS_DIR = ROOT / "data" / "builders"
SINCE = 2024
NEEDED = {"elite": (0, 1), "strong": (1, 2), "open": (2, 3)}   # topics for a (top finish, other prize)
MIN_WORDS = 150   # shorter writeups can't show how the thing was built


def _any(*patterns: str) -> re.Pattern:
    return re.compile("|".join(patterns), re.I)


# Matched against the start of the hackathon id, whose slugs are stabler than event names.
ELITE = re.compile("|".join([
    # Flagship student hackathons
    r"devpost:cal-?hacks", r"hackerearth:cal-hacks", r"devpost:uc-berkeley-ai-hackathon", r"devpost:ai-hackathon-2026$",
    r"devpost:treehacks", r"metagame:treehacks", r"devpost:hack-?mit", r"metagame:hackmit", r"devpost:makemit",
    r"devpost:pennapps", r"devpost:hackthenorth", r"devpost:mhacks(?!-x-google)", r"devpost:la-?hacks", r"devpost:la-ai-hackathon", r"devpost:hackprinceton",
    r"devpost:hackgt(?!2020$)", r"devpost:hackharvard", r"devpost:yhack", r"hackerearth:yhack", r"devpost:ychacks",
    r"devpost:(mit-)?reality-hack(?!-at-awe)", r"devpost:rv2019",
    # Europe
    r"devpost:(hack)?junction-?201\d$", r"junction:junction-", r"metagame:junction-2025", r"devpost:hackzurich",
    r"devpost:(hackcambridge|hack-cambridge|recurse$|ternary$)",
    # Selective company and industry events
    r"cerebralvalley:(claude-code-hackathon|built-with-|openai-codex|gpt5|gemini-3-(hack-sf|superhack))",
    r"metagame:(built-with-opus|openai-(gpt5|yc|codex-hackathon-sf)|yc-|spc-anthropic|gemini-api-developer)", r"devpost:(openai2025|gemini3)$",
    r"hackaday:prize-"
]))

# Large, competitive events a step below: the name alone isn't enough.
STRONG = re.compile("|".join([
    r"devpost:hackillinois", r"devpost:hacktx", r"devpost:hacktech", r"devpost:hackcmu", r"devpost:tartanhacks", r"devpost:hackrice", r"devpost:hackduke",
    r"devpost:code-for-good$", r"devpost:(hackatbrown|hack-brown)", r"devpost:(bigred|brh|big-red)", r"devpost:hackny", r"devpost:boilermake",
    r"devpost:bitcamp", r"devpost:hophacks", r"devpost:hackutd", r"devpost:shellhacks", r"devpost:knight-?hacks", r"devpost:vandyhacks", r"devpost:hackru",
    r"devpost:(devfest-?2|devfest2)", r"devpost:hacknyu", r"devpost:makeharvard", r"devpost:hoohacks", r"devpost:dubhacks", r"devpost:hackdavis",
    r"devpost:cruzhacks", r"devpost:sb-?hacks", r"devpost:sd-?hacks", r"devpost:starkhacks", r"devpost:ai-atl", r"devpost:hackgt2020",
    r"devpost:(uofthacks|makeuoft|genai-genesis|hack-?the-?6ix|hack-?western|mchacks|conuhacks|deltahacks|nwhacks|qhacks)",
    r"devpost:(hackupc|lauzhack|start-?hack|oxford-?hack|ichack|hackaburg|hackatum|junctionx)",
    r"devpost:disrupt(eu|ny|sf|berlin|europe)", r"devpost:(pytorch|opencv|openai$|anthropic|claude2|googlecloudmultiagents|geminilive|xprize|hpaistudio|arm-ai|nvidia)",
    r"devpost:mistral", r"imaginecup:", r"hackaday:", r"cerebralvalley:", r"metagame:", r"aitinkerers:", r"lablab:", r"msagents:", r"hfspaces:",
]))

CRYPTO_SOURCES = ("ethglobal", "colosseum", "dorahacks", "akindo", "hackquest")
# "polygon", "token" and "chain" are left out: they have ordinary technical meanings.
CRYPTO = re.compile(r"\b(blockchains?|web ?3|crypto|cryptocurrenc\w+|nfts?|defi|daos?|ethereum|solidity|solana|smart contracts?|on-?chain|bitcoin|metamask|"
                    r"hedera|stablecoins?|evm|polkadot|starknet|algorand|chainlink|ipfs|filecoin|hardhat|dapps?|hyperledger|web3\.?js|ethers\.?js|xrpl|usdc|polymarket|memecoins?|airdrops?)\b")

# Prizes that say little about the project. A record needs at least one other prize.
WEAK_PRIZE = _any(
    r"participa", r"pool prize", r"prize pool", r"just deploy", r"deployed? (on|a) ", r"qualifying", r"domain", r"beginner", r"first[- ]time",
    r"honou?rable", r"all (eligible|valid|submi)", r"swag", r"raffle", r"certificate", r"shortlist", r"semi-?final", r"grab bag",
    r"tindie credit", r"project submission", r"completion", r"blastoff", r"wolfram", r"feedback", r"starter bounty", r"funniest", r"meme", r"best (name|pitch|design|ui)\b",
)
# Won the event itself rather than one sponsor's track.
TOP_PRIZE = _any(r"\bgrand\b", r"\boverall\b", r"finalist", r"\bchampion", r"^winner$", r"\btop 1?\d\b", r"most technical", r"technically",
                 r"best hardware hack$", r"^(\W*)(1st|2nd|3rd|first|second|third)\b", r"(1st|2nd|3rd|first|second|third) place( prize| winners?)?$")
SPONSORED = _any(r"^\[", r"sponsor", r"best use", r"\btrack\b", r"presented by", r"challenge", r" -- ")

# Phrases match from the start of a word; a trailing space means the whole word. Punctuation counts as a space.
# Each entry is one topic: naming it five ways still counts once.
TOPICS = {
    "compilers": ("our compiler", "custom compiler", "own compiler", "wrote a compiler", "built a compiler", "own interpreter", "custom interpreter",
                  "own programming language", "a programming language for", "llvm ", "mlir ", "abstract syntax tree", "bytecode",
                  "transpiler", "recursive descent", "static analysis", "own parser", "type checker"),
    "kernel": ("ebpf ", "kernel module", "kernel driver", "linux kernel", "operating system from scratch", "kernel space", "hypervisor", "syscall", "bootloader", "device driver"),
    "GPU": ("cuda ", "compute shader", "webgpu", "glsl ", "hlsl ", "opencl ", "vulkan ", "tensorrt", "fragment shader"),
    "FPGA": ("fpga", "verilog", "systemverilog", "vhdl ", "risc v ", "riscv "),
    "PCB design": ("custom pcb", "our own pcb", "designed a pcb", "designed the pcb", "designed our pcb", "pcb design", "kicad", "altium"),
    "firmware": ("firmware", "freertos", "stm32", "bare metal", "i2c ", "spi bus", "can bus"),
    "control": ("pid control", "pid loop", "pid tuning", "kalman filter", "inverse kinematics", "model predictive control", "sensor fusion", "motor control",
                "robotic arm", "robot arm", "quadcopter", "exoskeleton", "autonomous rover", "autonomous drone", "self balancing"),
    "robot navigation": ("slam ", "visual odometry", "lidar", "point cloud", "ros node", "ros topic", "ros package", "ros2", "path planning", "occupancy grid"),
    "3D vision": ("homograph", "epipolar", "triangulat", "camera calibration", "gaussian splat", "nerf ", "structure from motion", "photogrammetry",
                  "optical flow", "pose estimation", "depth estimation", "semantic segmentation", "instance segmentation", "stereo vision", "3d reconstruction"),
    "rendering": ("ray tracing", "raytracing", "ray tracer", "raytracer", "ray marching", "raymarching", "signed distance f", "path tracer", "marching cubes", "custom shader", "own renderer", "procedural generation"),
    "model training": ("trained our own", "trained our model", "trained a custom", "trained a model", "trained a neural", "training our own", "training a custom",
                       "we trained", "i trained", "custom trained", "we fine tuned", "we finetuned",
                       "fine tuned a", "fine tuned our", "fine tuned the", "fine tuning a", "fine tuning our", "finetuned a", "qlora ", "lora adapter"),
    "ML internals": ("loss function", "backprop", "attention head", "attention mechanism", "attention layer", "autoencoder", "contrastive l", "latent space",
                     "state space model"),
    "reinforcement learning": ("reinforcement learning", "ppo ", "grpo ", "dpo ", "q learning", "reward function", "reward model", "reward shaping", "sim to real", "sim2real"),
    "inference": ("quantized", "quantization", "vllm ", "kv cache", "speculative decoding", "onnx ", "llama cpp", "on device inference"),
    "signal processing": ("fft ", "ffts ", "fourier", "mfcc", "spectrogram", "bandpass", "band pass", "eeg ", "emg ", "ecg ", "brain computer", "beamform", "software defined radio", "demodulat"),
    "distributed systems": ("raft consensus", "paxos", "crdt", "consensus algorithm", "consensus protocol", "distributed hash table", "gossip protocol", "byzantine",
                            "mesh network", "operational transform"),
    "cryptography": ("zero knowledge", "zk snark", "zksnark", "zk stark", "zk proof", "zkp ", "circom ", "homomorphic", "multi party computation",
                     "multiparty computation", "elliptic curve", "threshold signature", "trusted execution"),
    "security research": ("reverse engineer", "fuzzer", "fuzzing", "disassembl", "ghidra", "buffer overflow", "symbolic execution", "formal verification",
                          "formally verif", "smt solver", "z3 "),
    "systems": ("lock free", "zero copy", "simd ", "shared memory", "memory mapped", "custom allocator", "webassembly", "wasm ", "grpc ", "b tree "),
    "algorithms": ("dynamic programming", "a star algorithm", "a star search", "dijkstra", "monte carlo", "simulated annealing", "linear program", "integer program",
                   "convex optimi", "genetic algorithm", "finite element", "markov chain", "markov decision", "graph neural",
                   "a search algorithm", "constraint solver", "travelling salesman", "traveling salesman", "bayesian"),
    "computational biology": ("protein fold", "protein struct", "protein language", "alphafold", "molecular docking", "molecular dynamics", "crispr ", "genome sequenc",
                              "genomic sequenc", "single cell"),
    "simulation": ("physics simulation", "physics engine", "fluid simulation", "fluid dynamics", "rigid body", "differential equation", "navier stokes", "runge kutta",
                   "n body"),
    "emulation": ("emulator", "assembly language", "x86", "arm assembly", "game boy", "gameboy"),
    "networking": ("raw socket", "packet sniff", "packet capture", "network packet", "custom protocol", "nat traversal", "hole punch", "udp ", "bluetooth low energy", "lora radio",
                   "lorawan"),
    "quantum": ("qubit", "qiskit", "quantum circuit", "vqe ", "qaoa "),
}

REPO = _any(r"//(www\.)?(github|gitlab|bitbucket)\.(com|org)/")


@dataclass
class Verdict:
    event: str           # "elite", "strong" or "open": the best event it won at
    top: bool            # top finish there, not a sponsor's or side prize
    topics: list[str]
    writeup: str = ""


def topics(p: Project) -> list[str]:
    raw = " ".join([p.title, p.tagline or "", p.description or "", *p.tech]).lower()
    text = f" {' '.join(re.sub(r'[^a-z0-9]+', ' ', raw).split())} "
    return [name for name, phrases in TOPICS.items() if any(" " + phrase in text for phrase in phrases)]


def is_crypto(p: Project) -> bool:
    """Built on or for a blockchain, going by its source, event, prizes, pitch and tags; one passing mention in the writeup is fine."""
    headline = " ".join([p.title, p.tagline or "", p.hackathon.name, *p.prizes, *p.tech]).lower()
    return p.source in CRYPTO_SOURCES or bool(CRYPTO.search(headline)) or len(CRYPTO.findall((p.description or "").lower())) > 1


def year(p: Project) -> int:
    """Year of the event, from its name when it has no date; 0 when unknown."""
    named = re.search(r"\b20[12]\d\b", p.hackathon.name)
    return int((p.hackathon.end or p.hackathon.start or (named[0] if named else "0"))[:4])


def judge(records: list[Project]) -> Verdict | None:
    """Verdict for one project's records (one per hackathon it won), or None when it misses the bar."""
    records = [r for r in records if year(r) >= SINCE]
    wins = []
    for r in records:
        prizes = [x for x in r.prizes if not WEAK_PRIZE.search(x)]
        if prizes:
            event = "elite" if ELITE.match(r.hackathon.id) else "strong" if STRONG.match(r.hackathon.id) else "open"
            wins.append((event, any(TOP_PRIZE.search(x) and not SPONSORED.search(x) for x in prizes)))
    if not wins or any(is_crypto(r) for r in records):
        return None
    shows_work = (any(REPO.search(link) for r in records for link in r.links)
                  and max(len((r.description or "").split()) for r in records) >= MIN_WORDS)
    if not shows_work:
        wins = [win for win in wins if win[0] != "open"]
        if not wins:
            return None
    found = max((topics(r) for r in records), key=len)
    event, top = min(wins, key=lambda win: NEEDED[win[0]][not win[1]])
    return Verdict(event, top, found) if len(found) >= NEEDED[event][not top] else None


def passing() -> dict[str, Verdict]:
    by_id: dict[str, list[Project]] = {}
    for record in read_all():
        by_id.setdefault(record.id, []).append(record)
    kept: dict[tuple, tuple[str, Verdict]] = {}
    for id, records in by_id.items():
        if verdict := judge(records):
            # Teams resubmit one project to several events under new ids: keep its best showing.
            key = (records[0].title.lower().strip(), (records[0].tagline or id).lower().strip())
            if key not in kept or list(NEEDED).index(verdict.event) < list(NEEDED).index(kept[key][1].event):
                verdict.writeup = max((r.description or "" for r in records), key=len)
                kept[key] = (id, verdict)
    return dict(kept.values())


def builders() -> list[tuple[Project, list[str]]]:
    """Personal projects and their topics. One found in several places is listed once: from GitHub, else Hacker News, else X."""
    projects = [p for p in read_all(BUILDERS_DIR) if not is_crypto(p)]
    seen: set[str] = set()
    out = []
    for p in sorted(projects, key=lambda p: ("github", "hackernews", "x").index(p.source)):
        # A GitHub project is known by its site and its repository; sites are shared (a homepage), so only the others are dropped.
        links = {re.sub(r"^https?://(www\.)?|/$", "", link.lower()) for link in ((p.url, p.links[0]) if p.source == "github" else (p.url,))}
        if p.source == "github" or not links & seen:
            out.append((p, topics(p)))
        seen |= links
    return out


def main() -> None:
    kept = passing().values()
    print(f"{len(kept):,} winners pass, plus {len(builders()):,} personal projects")
    for (event, top), n in sorted(Counter((v.event, v.top) for v in kept).items()):
        print(f"  {event:7}{'top finish' if top else 'other prize':12}{n:6,}")


if __name__ == "__main__":
    main()
