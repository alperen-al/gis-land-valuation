"""Registers the trained LightGBM model as version 1 and scores the listings (spatial-block out-of-fold)."""
import json, joblib, datetime, shutil
import core
obj = joblib.load("results/best_model.joblib")
meta = obj["meta"]; L = core.load_listings()
levels = core.group_levels(L)
meta = {**meta, "levels": levels, "version": 1, "n_train": int(len(L))}
scored, cv = core.score_listings(L, meta["params"], levels, meta["features"])
meta["trained"] = datetime.date.today().isoformat()
joblib.dump({"model": obj["model"], "meta": meta}, "models/model_v1.joblib")
json.dump([{"version": 1, "file": "model_v1.joblib", "date": meta["trained"], "n_train": int(len(L)),
            "cv": cv, "n_added": 0}], open("models/versions.json", "w"), indent=2)
scored.to_csv("results/listings_scored.csv", index=False)
print(json.dumps(cv, indent=1)); print(scored.deger_sinifi.value_counts())
