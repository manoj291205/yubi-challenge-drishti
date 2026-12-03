# Drishti

India-calibrated illiquid-bond valuation: a point price plus a calibrated, backtested interval for corporate bonds that rarely trade. Yubi Engineering Campus Challenge, Problem 2.

## Run

```
make run
```

Raw fallback: `docker build -t yubi-p2 . && docker run --rm -p 8000:8000 yubi-p2`. Then open http://localhost:8000. Expected cold time: under 3 minutes.

Prerequisites: Docker. For local work: `uv` and `make`.

This README is a skeleton; the full version (architecture, `DATA_DIR`, stress, screenshots) is written in M12.
