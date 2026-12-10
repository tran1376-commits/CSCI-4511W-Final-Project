import argparse
import sys


def bench(runs):
    """Runs the same benchmark as the Run all button, but without needing pygame."""
    from benchmark import Batch, save_csv
    batch = Batch(runs)
    while not batch.finished:
        batch.step()
    last = None
    for r in batch.rows():
        if r["map"] != last:
            last = r["map"]
            print(f"\n{last} map, {runs} runs each")
        t = "   -  " if r["avg_time_escaped"] is None else f"{r['avg_time_escaped']:6.1f}"
        print(f"  {r['algorithm']:<22} escaped={r['escaped_pct']:4.0f}%  caught={r['caught_pct']:4.0f}%  time={t}  "
              f"alerts={r['avg_alerts']:4.2f}  risk={r['avg_risk']:5.1f}  nodes={r['avg_nodes']:7.0f}  ms={r['avg_ms']:6.1f}")
    for label, why in batch.skipped():
        print(f"\nskipped {label}: {why}")
    if batch.rows():
        print("\nSaved", save_csv(batch.rows()))


def main():
    ap = argparse.ArgumentParser(description="ESCAPE - shortest path vs safest path")
    ap.add_argument("--bench", action="store_true", help="every algorithm on every map in the console, saves results.csv")
    ap.add_argument("--runs", type=int, default=50, help="games per algorithm per map (with --bench)")
    args = ap.parse_args()
    if args.bench:
        bench(args.runs)
        return
    try:
        from gui import App
    except ImportError:
        sys.exit("pygame is not installed. Run:  pip install pygame")
    App().run()


if __name__ == "__main__":
    main()