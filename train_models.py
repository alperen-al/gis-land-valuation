"""CME434 - GIS and ML based land parcel valuation (Manisa, Yunusemre).
Pipeline: Moran's I / LISA -> nested spatial block CV (RF, XGBoost, LightGBM)
-> hyper-parameter tuning -> SHAP -> saved best model.

Usage:
    python train_models.py moran
    python train_models.py cv rf|xgb|lgbm
    python train_models.py final
Input : regression_dataset.csv (or regression_dataset_public.csv)
Output: results/ folder
"""
# =====================================================================================
# train_models.py — MODEL EĞİTİMİ (çevrimdışı, bir kez çalıştırılır; web uygulaması bunu çalıştırmaz)
# Sıra:  1) python train_models.py moran      -> mekânsal otokorelasyon (Moran's I, LISA haritası)
#        2) python train_models.py cv rf / xgb / lgbm -> her model iç içe mekânsal CV ile değerlendirilir
#        3) python train_models.py final      -> karşılaştırma tablosu, 3 modelin ayarı, SHAP, en iyi model kaydı
# Çıktılar results/ klasörüne yazılır (CSV tablolar, PNG grafikler, best_model.joblib).
# =====================================================================================
import sys, re, json, warnings, datetime
import numpy as np, pandas as pd, joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.cluster import KMeans
from sklearn.model_selection import GroupKFold, RandomizedSearchCV
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error, median_absolute_error
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor

warnings.filterwarnings("ignore")
# Girdi ve sabitler. SEED=42 tüm rastgele işlemleri tekrarlanabilir yapar.
# N_BLOCKS=10 mekânsal blok, N_OUTER=5 dış katman (değerlendirme), N_INNER=3 iç katman (ayar), N_ITER=20 denenen ayar.
DATA = "data/regression_dataset_public.csv"
OUT = "results"
SEED = 42
N_BLOCKS, N_OUTER, N_INNER, N_ITER = 10, 5, 3, 20
import os; os.makedirs(OUT, exist_ok=True)

# Türkçe karakterleri ASCII'ye çevirip sütun adlarını temizler (LightGBM özel karakterli sütun adını kabul etmez).
TR = str.maketrans("ğüşıöçĞÜŞİÖÇ", "gusiocGUSIOC")
def clean(s):
    return re.sub(r"[^0-9a-zA-Z_]+", "_", str(s).translate(TR)).strip("_")

# VERİYİ HAZIRLAMA
# Hedef (y) = log(birim fiyat TL/m²). Neden log: fiyatlar çok çarpık dağılır (birkaç çok pahalı ilan var);
#   log ölçeği uç değerlerin modeli domine etmesini engeller ve hatayı yüzde gibi yorumlamayı sağlar.
# Kategorik sütunlarda 10'dan az görülen değerler 'Diger' yapılır, sonra one-hot (0/1) sütunlara çevrilir.
# X = m² + 15 özellik + one-hot kategoriler.
def load():
    df = pd.read_csv(DATA)
    df["target"] = np.log(df["unit_tl_m2"])   # hedef ayrı sütunda: "y" UTM koordinatıdır, üzerine yazılmamalı
    cats = ["imar_durumu", "tapu_durumu", "kimden"]
    for c in cats:
        vc = df[c].value_counts()
        rare = vc[vc < 10].index
        df[c] = df[c].where(~df[c].isin(rare), "Diger")
    num = ["m2", "ndvi", "ndbi", "mndwi", "ntl", "elev", "slope", "builtup", "built_change",
           "dist_center", "dist_main_road", "dist_bus_stop", "dist_school", "dist_hospital",
           "dist_park", "dist_water"]
    X = pd.concat([df[num], pd.get_dummies(df[cats], dtype=int)], axis=1)
    X.columns = [clean(c) for c in X.columns]
    assert X.columns.is_unique
    return df, X

# İlanları koordinatlarına göre KMeans ile 10 mekânsal bloğa böler (mekânsal CV'nin grupları).
def blocks(df):
    return KMeans(N_BLOCKS, random_state=SEED, n_init=10).fit_predict(df[["x", "y"]])

# ---------------------------------------------------------------- Moran / LISA
# MORAN'S I ve LISA (mekânsal otokorelasyon)
# Soru: yakın arsaların fiyatları birbirine benziyor mu? Komşuluk: her ilan için en yakın 8 ilan (KNN k=8), satır standardize.
# Global Moran's I > 0 ve p < 0,05 ise fiyatlar mekânsal olarak kümelenir (bizde I = 0,331, z = 12,35, p = 0,001).
# Anlamlılık 999 permütasyonla test edilir. LISA (yerel Moran) her ilanı High-High, Low-Low vb. kümeye ayırır -> lisa_map.png.
# Aynı koordinatlı ilanlar için 1 m'lik küçük kaydırma (jitter) eklenir; yoksa komşuluk hesabı bozulur.
def moran():
    from libpysal.weights import KNN
    from esda.moran import Moran, Moran_Local
    df, _ = load()
    rng = np.random.default_rng(SEED)
    xy = df[["x", "y"]].values + rng.normal(0, 1.0, (len(df), 2))  # 1 m jitter: identical coordinates
    w = KNN.from_array(xy, k=8); w.transform = "r"
    res = {}
    for name, v in [("log_unit_tl_m2", df["target"].values), ("unit_tl_m2", df["unit_tl_m2"].values)]:
        np.random.seed(SEED)                                   # reproducible permutation test
        m = Moran(v, w, permutations=999)
        res[name] = {"I": round(m.I, 4), "E[I]": round(m.EI, 4), "z_sim": round(m.z_sim, 3), "p_sim": m.p_sim}
    lm = Moran_Local(df["target"].values, w, permutations=999, seed=SEED)
    lab = np.where(lm.p_sim < 0.05, lm.q, 0)
    names = {0: "Not significant", 1: "High-High", 2: "Low-High", 3: "Low-Low", 4: "High-Low"}
    colors = {0: "#d9d9d9", 1: "#d7191c", 2: "#abd9e9", 3: "#2c7bb6", 4: "#fdae61"}
    res["lisa_counts"] = {names[k]: int((lab == k).sum()) for k in names}
    res["weights"] = "KNN k=8, row-standardised, 999 permutations"
    json.dump(res, open(f"{OUT}/moran_results.json", "w"), indent=2)
    fig, ax = plt.subplots(figsize=(7, 7))
    for k in names:
        s = lab == k
        ax.scatter(df["longitude"][s], df["latitude"][s], c=colors[k], s=28 if k else 14,
                   edgecolor="k" if k else "none", linewidth=0.3, label=f"{names[k]} ({s.sum()})")
    ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
    ax.set_title("LISA cluster map - log(unit price TL/m2), p<0.05"); ax.legend(loc="best", fontsize=8)
    fig.tight_layout(); fig.savefig(f"{OUT}/lisa_map.png", dpi=200); plt.close(fig)
    print(json.dumps(res, indent=2))

# ---------------------------------------------------------------- models
# Üç modelin hiper-parametre arama uzayları (RandomizedSearchCV bu listelerden rastgele 20 kombinasyon dener).
def space(name):
    if name == "rf":
        return (RandomForestRegressor(random_state=SEED, n_jobs=1),
                {"n_estimators": [200, 400], "max_depth": [4, 6, 8, None],
                 "min_samples_leaf": [1, 2, 4, 8], "max_features": [0.3, 0.5, 0.7, 1.0]})
    if name == "xgb":
        return (XGBRegressor(random_state=SEED, n_jobs=1, verbosity=0),
                {"n_estimators": [200, 400, 600], "learning_rate": [0.02, 0.05, 0.1],
                 "max_depth": [2, 3, 4, 5], "subsample": [0.6, 0.8, 1.0],
                 "colsample_bytree": [0.5, 0.7, 1.0], "min_child_weight": [1, 3, 5],
                 "reg_lambda": [1, 5, 10]})
    if name == "lgbm":
        return (LGBMRegressor(random_state=SEED, n_jobs=1, verbose=-1, subsample_freq=1),
                {"n_estimators": [200, 400, 600], "learning_rate": [0.02, 0.05, 0.1],
                 "num_leaves": [4, 8, 16], "min_child_samples": [5, 10, 20],
                 "subsample": [0.6, 0.8, 1.0], "colsample_bytree": [0.5, 0.7, 1.0],
                 "reg_lambda": [1, 5, 10]})
    raise ValueError(name)

# HİPER-PARAMETRE AYARI: RandomizedSearchCV, gruplu (mekânsal) katmanlarla; ölçüt log ölçeğinde RMSE (küçük = iyi).
def tune(name, X, y, g, n_splits):
    est, grid = space(name)
    s = RandomizedSearchCV(est, grid, n_iter=N_ITER, cv=GroupKFold(n_splits),
                           scoring="neg_root_mean_squared_error", random_state=SEED, n_jobs=-1)
    s.fit(X, y, groups=g)
    return s

# Değerlendirme ölçütleri: log tahminler exp() ile TL/m²'ye çevrilir; TL/m² ve log ölçeğinde R², RMSE, MAE, MedAE.
def metrics(y_true_log, pred_log):
    yt, yp = np.exp(y_true_log), np.exp(pred_log)
    return {"R2_TLm2": r2_score(yt, yp), "RMSE_TLm2": mean_squared_error(yt, yp) ** 0.5,
            "MAE_TLm2": mean_absolute_error(yt, yp), "MedAE_TLm2": median_absolute_error(yt, yp),
            "R2_log": r2_score(y_true_log, pred_log), "RMSE_log": mean_squared_error(y_true_log, pred_log) ** 0.5}

# İÇ İÇE (NESTED) MEKÂNSAL ÇAPRAZ DOĞRULAMA
# Dış döngü (5 katman): bir grup mekânsal blok test için ayrılır. İç döngü (3 katman): yalnızca eğitim bloklarıyla ayar yapılır.
# Böylece test verisi ne eğitimde ne ayarda görülür -> doğruluk tahmini dürüsttür.
# Karşılaştırma için 'baseline' = eğitim verisinin medyan fiyatını herkese tahmin etmek (model bundan iyi olmalı).
def cv(name):
    df, X = load(); y = df["target"].values; g = blocks(df)
    oof = np.zeros(len(df)); base = np.zeros(len(df)); folds = []
    for k, (tr, te) in enumerate(GroupKFold(N_OUTER).split(X, y, g)):
        s = tune(name, X.iloc[tr], y[tr], g[tr], N_INNER)      # tuning only on training blocks
        oof[te] = s.best_estimator_.predict(X.iloc[te])
        base[te] = np.median(y[tr])
        m = metrics(y[te], oof[te]); m["fold"] = k; folds.append(m)
        print(name, "fold", k, {a: round(b, 3) for a, b in m.items()}, flush=True)
    pooled = metrics(y, oof)
    pd.DataFrame(folds).to_csv(f"{OUT}/cv_folds_{name}.csv", index=False)
    pd.DataFrame({"id": df["id"], "y_true": df["unit_tl_m2"], "pred": np.exp(oof),
                  "baseline_median": np.exp(base)}).to_csv(f"{OUT}/oof_{name}.csv", index=False)
    json.dump({"pooled": pooled, "baseline": metrics(y, base)}, open(f"{OUT}/cv_{name}.json", "w"), indent=2)
    print(name, "POOLED", {a: round(b, 3) for a, b in pooled.items()})

# FİNAL AŞAMA
#  1) üç modelin CV sonuçları model_comparison.csv'de toplanır; log RMSE'si en düşük model seçilir (LightGBM)
#  2) her model tüm veriyle 20 ayar denenerek ayarlanır (tuning_results_*.csv, tuning_summary.csv)
#  3) en iyi model SHAP ile açıklanır: hangi özellik tahmini ne kadar, hangi yönde etkiliyor (shap_bar / shap_beeswarm)
#  4) model ve meta bilgisi (parametreler, sütunlar, hedef) best_model.joblib olarak kaydedilir.
def final():
    import shap
    df, X = load(); y = df["target"].values; g = blocks(df)
    rows, best = [], None
    for name, label in [("rf", "Random Forest"), ("xgb", "XGBoost"), ("lgbm", "LightGBM")]:
        r = json.load(open(f"{OUT}/cv_{name}.json"))
        rows.append({"Model": label, **{k: round(v, 3) for k, v in r["pooled"].items()}})
        if name == "rf":
            rows.insert(0, {"Model": "Baseline (median)", **{k: round(v, 3) for k, v in r["baseline"].items()}})
        if best is None or r["pooled"]["RMSE_log"] < best[1]:
            best = (name, r["pooled"]["RMSE_log"], label)
    pd.DataFrame(rows).to_csv(f"{OUT}/model_comparison.csv", index=False)
    name, _, label = best
    searches, tuning_rows = {}, []
    for nm, lb in [("rf", "Random Forest"), ("xgb", "XGBoost"), ("lgbm", "LightGBM")]:
        s_ = tune(nm, X, y, g, N_OUTER)                   # tuning on all data (5 spatial folds), every model
        cvr = pd.DataFrame(s_.cv_results_)
        cvr = cvr[["params", "mean_test_score", "std_test_score", "rank_test_score"]].sort_values("rank_test_score")
        cvr["RMSE_log"] = -cvr["mean_test_score"]
        cvr.to_csv(f"{OUT}/tuning_results_{nm}.csv", index=False)
        tuning_rows.append({"Model": lb, "n_settings_tried": len(cvr), "best_RMSE_log": round(cvr.RMSE_log.min(), 4),
                            "worst_RMSE_log": round(cvr.RMSE_log.max(), 4), "best_params": json.dumps(
                                {k: (v.item() if hasattr(v, "item") else v) for k, v in s_.best_params_.items()})})
        searches[nm] = s_
    pd.DataFrame(tuning_rows).to_csv(f"{OUT}/tuning_summary.csv", index=False)
    s = searches[name]
    model = s.best_estimator_
    import shap
    # SHAP: her tahmini özelliklerin katkılarına ayırır; ortalama |SHAP| = özelliğin genel önemi.
    ex = shap.TreeExplainer(model); sv = ex.shap_values(X)
    plt.figure(); shap.summary_plot(sv, X, plot_type="bar", show=False, max_display=15)
    plt.tight_layout(); plt.savefig(f"{OUT}/shap_bar.png", dpi=200); plt.close()
    plt.figure(); shap.summary_plot(sv, X, show=False, max_display=15)
    plt.tight_layout(); plt.savefig(f"{OUT}/shap_beeswarm.png", dpi=200); plt.close()
    imp = pd.Series(np.abs(sv).mean(0), index=X.columns).sort_values(ascending=False)
    imp.to_csv(f"{OUT}/shap_importance.csv", header=["mean_abs_shap"])
    meta = {"best_model": label, "params": {k: (v.item() if hasattr(v, "item") else v) for k, v in s.best_params_.items()},
            "target": "log(unit_tl_m2)", "features": list(X.columns),
            "version": "v1", "trained": datetime.date.today().isoformat(), "n_train": int(len(df))}
    joblib.dump({"model": model, "meta": meta}, f"{OUT}/best_model.joblib")
    json.dump(meta, open(f"{OUT}/best_model_meta.json", "w"), indent=2, ensure_ascii=False)
    print(pd.DataFrame(rows).to_string(index=False)); print("BEST:", label, meta["params"])
    print(imp.head(10).round(4).to_string())

# Komut satırından aşama seçimi: python train_models.py moran | cv lgbm | final
if __name__ == "__main__":
    stage = sys.argv[1]
    if stage == "moran": moran()
    elif stage == "cv": cv(sys.argv[2])
    elif stage == "final": final()
