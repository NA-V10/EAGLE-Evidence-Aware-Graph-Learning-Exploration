"""Draw the README charts (light and dark SVG) from the saved reports. Run from the repository root:
python evaluation/make_charts.py"""
import json
from pathlib import Path

R, OUT = Path("evaluation/reports"), Path("docs/assets")
THEMES = {"light": dict(bg="#ffffff", ink="#191919", sub="#666666", grid="#e4e4e4", s=["#9a9a9a", "#84b9f3", "#1b64be"]),
          "dark": dict(bg="#191919", ink="#efefef", sub="#9c9c9c", grid="#383838", s=["#7a7a7a", "#1757ac", "#6aabf1"])}
SYSTEMS = [("E0_vector", "Vector search"), ("E0p_hybrid_llm_pick", "EAGLE, one-call pick"),
           ("E9_splitting_final_pick", "EAGLE, question splitting")]
SETS = [("MuSiQue", "musique_200_299_run10"), ("HotpotQA", "hotpotqa_splitting_run12"),
        ("2WikiMultiHopQA", "2wikimultihopqa_splitting_run12")]
FONT = "font-family=\"-apple-system,'Segoe UI',Helvetica,Arial,sans-serif\""


def text(x, y, s, fill, size=13, anchor="start", weight=400):
    return f'<text x="{x:.1f}" y="{y:.1f}" fill="{fill}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}">{s}</text>'


def svg(w, h, t, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{title}" {FONT}><title>{title}</title><rect width="{w}" height="{h}" rx="10" fill="{t["bg"]}"/>'
            + "".join(body) + "</svg>\n")


def retrieval(t):
    b, data = [], {d: json.loads((R / p / "results.json").read_text(encoding="utf-8"))["summary"] for d, p in SETS}
    b.append(text(28, 34, "More of the right evidence, far less noise", t["ink"], 19, weight=600))
    b.append(text(28, 55, "100 multi-hop questions per dataset", t["sub"], 13))
    x = 28
    for i, (_, name) in enumerate(SYSTEMS):
        b.append(f'<rect x="{x}" y="72" width="12" height="12" rx="3" fill="{t["s"][i]}"/>' + text(x + 18, 83, name, t["ink"]))
        x += 44 + len(name) * 7
    for px, metric, head in ((28, "R@5", "Needed evidence found in the top 5 (higher is better)"),
                             (468, "irrelevant_ratio", "Irrelevant text in the context (lower is better)")):
        base, top, bw = 330, 150, 34
        b.append(text(px, 122, head, t["ink"], 14, weight=600))
        b.append(f'<line x1="{px}" x2="{px + 404}" y1="{base}" y2="{base}" stroke="{t["grid"]}"/>')
        for g, (d, _) in enumerate(SETS):
            gx = px + 12 + g * 136
            for i, (s, _) in enumerate(SYSTEMS):
                v = data[d][s][metric]
                h, bx = v * (base - top), gx + i * (bw + 2)
                r = min(4, h)
                b.append(f'<path d="M{bx},{base}v{-(h - r):.1f}q0,{-r:.1f} {r:.1f},{-r:.1f}h{bw - 2 * r:.1f}q{r:.1f},0 {r:.1f},{r:.1f}v{h - r:.1f}z" fill="{t["s"][i]}"/>')
                b.append(text(bx + bw / 2, base - h - 6, f"{100 * v:.1f}%", t["ink"], 11, "middle", 600 if i == 2 else 400))
            b.append(text(gx + 53, base + 20, d, t["sub"], 13, "middle"))
    return svg(900, 372, t, "Evidence recall and irrelevant context on three datasets; values are in the table below", b)


def answers(t):
    # run 15: MuSiQue and HotpotQA are in one report, 2Wiki in another; pooled over the same 300 questions
    rows: dict[str, list[float]] = {}
    for p in ("answers_run14", "answers_run15_closed_book", "answers_run15_2wiki"):
        pq = json.loads((R / p / "results.json").read_text(encoding="utf-8"))["per_query"]
        for d, systems in pq.items():
            for s, qs in systems.items():
                rows.setdefault(s, {}).update({(d, q["id"]): q["f1"] for q in qs})
    names = [("E0h_hybrid", "Hybrid search"), ("closed_book", "Model alone, no documents"),
             ("E0p_hybrid_llm_pick", "EAGLE, one-call pick"), ("E9g_splitting_final_pick_no_graph", "EAGLE, question splitting")]
    b = [text(28, 34, "Searching step by step gives better answers", t["ink"], 19, weight=600),
         text(28, 55, "Answer F1, same model, 300 questions from the three datasets", t["sub"])]
    for i, (s, name) in enumerate(names):
        assert len(rows[s]) == 300, (s, len(rows[s]))
        v, y = sum(rows[s].values()) / 300, 78 + i * 38
        w, fill = v * 700, t["s"][0 if i < 2 else i - 1]
        b.append(text(228, y + 17, name, t["ink"], 13, "end"))
        b.append(f'<path d="M240,{y}h{w - 4:.1f}q4,0 4,4v16q0,4 -4,4h{-(w - 4):.1f}z" fill="{fill}"/>')
        b.append(text(240 + w + 8, y + 17, f"{v:.3f}", t["ink"], 13, weight=600 if i == 3 else 400))
        print(name, round(v, 4))
    return svg(900, 240, t, "Answer F1 over 300 questions by system; values are in the table below", b)


OUT.mkdir(parents=True, exist_ok=True)
for mode, theme in THEMES.items():
    (OUT / f"retrieval-{mode}.svg").write_text(retrieval(theme), encoding="utf-8")
    (OUT / f"answers-{mode}.svg").write_text(answers(theme), encoding="utf-8")
