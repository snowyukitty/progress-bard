"""Compare the browser formula compiler (commission/scene.js) with the Python host on the same inputs."""
import json
import math
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"commission"))
from score import formula, NAMES  # noqa: E402

CASES = [
    "1+2*3", "-2*3", "2*-3", "(1+2)*3", "7%3", "-7%3", "7%-3", "-7.5%2", "1/4", "t*2-p", "1<2", "2<=2",
    "3==3", "3!=3", "(1<2)<3", "1e3+2", ".5*4", "5.*2", "sin(t)+cos(p)", "sqrt(9)", "abs(-3)", "floor(-1.5)",
    "ceil(1.2)", "min(1,2)", "max(1,2)", "clip(2)", "ease(0.25)", "mix(0,10,0.3)", "atan2(1,1)",
    "--3", "+-+3", "mix(left,right,s)", "1/(t-1)", "sqrt(-1)", "1%0", "1<2<3", "3**2", "3//2", "foo", "open(1)",
    "abs(1,2)", "1e9*1", "s", "True", "a and b", "min(1)", "(1", "1)", "1 2", "",
    "55+890*mix(left,right,s)+sin(s*30-t)*4*(1-quiet)",
    "64-10*sqrt(clip(1-(2*s-1)*(2*s-1)))",
]
ENV = dict(t=1.0, d=10.0, p=0.1, quiet=0, W=1000, H=110, k=0, m=3, pi=math.pi, tau=math.tau, elapsed=1.0, q=0.5,
           a=0.0, b=2.0, left=0.0, right=0.2, u=0.5, active=1, i=0, count=1, r=0.0, s=0.25)


def python_side(src):
    try:
        fn, cost = formula(src, NAMES | {"s"})
    except ValueError as e:
        return {"error": "compile"}
    try:
        return {"value": float(fn(ENV)), "cost": cost}
    except (ValueError, ArithmeticError) as e:
        return {"error": "runtime", "cost": cost}


def js_side():
    script = f"""
const S = require({json.dumps(str(ROOT/'commission'/'scene.js'))});
const env = {json.dumps(ENV)};
const names = new Set([...S.NAMES, 's']);
const out = {json.dumps(CASES)}.map(src => {{
  let fn, cost;
  try {{ [fn, cost] = S.formula(src, names); }} catch (e) {{ return {{error: 'compile'}}; }}
  try {{ return {{value: fn(env), cost}}; }} catch (e) {{ return {{error: 'runtime', cost}}; }}
}});
console.log(JSON.stringify(out));
"""
    return json.loads(subprocess.check_output(["node", "-e", script], text=True))


def main():
    bad = 0
    for src, js in zip(CASES, js_side()):
        py = python_side(src)
        same = py.keys() == js.keys() and py.get("error") == js.get("error") and py.get("cost") == js.get("cost") \
            and ("value" not in py or abs(py["value"] - js["value"]) <= 1e-9 * max(1, abs(py["value"])))
        if not same:
            bad += 1
            print(f"MISMATCH {src!r}: python={py} js={js}")
    print(f"{len(CASES)-bad}/{len(CASES)} formulas agree")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
