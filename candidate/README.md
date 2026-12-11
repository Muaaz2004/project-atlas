# ATLAS submission: trust nothing, verify everything

Start with `report/report.html` (open in a browser) and `ARCHITECTURE.md`.

```
npm run validate -- --level 1
npm run validate -- --level 2
node candidate/black-box/store.js verify
node candidate/experiments/stress_test.js 30 60     # about 8 minutes
python candidate/vision/test_and_benchmark.py       # from the repo root; needs vision/requirements.txt
python candidate/report/build.py                    # rebuild the report
```
