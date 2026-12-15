# arXiv Paper Digest

A daily, ranked digest of new arXiv papers on the topics I research: text-to-SQL, LoRA / parameter-efficient fine-tuning, model cascades and low-resource (Bengali) NLP. It runs on **GitHub Actions** with no server, commits each day's digest to [`digests/`](digests/), and can push the top 5 titles to my phone through **ntfy.sh**.

It began as an n8n workflow (Schedule → arXiv API → XML parse → notification). This version is plain Python, so it is tested and runs on a free CI schedule.

## Pipeline

```
GitHub Actions cron (daily)
   └─▶ arXiv API (newest papers in cs.CL, cs.LG, cs.AI, cs.DB)
        └─▶ parse Atom XML ─▶ time-window filter ─▶ de-duplicate
             └─▶ weighted keyword scoring (title ×2, abstract ×1)
                  └─▶ digests/YYYY-MM-DD.md  +  optional ntfy push
```

## Configure

Edit [`config.toml`](config.toml) to set categories, the time window, the digest size and keyword weights.

To get phone alerts, add a repository secret `NTFY_TOPIC` (Settings → Secrets → Actions) and subscribe to that topic in the ntfy app.

## Run locally

```bash
pip install -r requirements.txt
python digest.py --hours 48 --top 15
pytest -q
```

## Roadmap

- [ ] Rank with sentence embeddings instead of keywords only
- [ ] Weekly summary of the week's top papers written by an LLM
- [ ] Store paper metadata in SQLite/DuckDB to track topic trends over time
