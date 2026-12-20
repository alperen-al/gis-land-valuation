"""Read-only source code browser shown in the app's "Kodlar" tab (questions A–Z, page by page, all files)."""
# =====================================================================================
# code_viewer.py — KAYNAK KOD GÖRÜNTÜLEYİCİ ("💻 Kodlar" sekmesi)
# Amaç: sunumda "bunu nasıl yaptınız?" sorusuna anında ilgili kodu açıp göstermek.
#  • Sorular (A–Z): hocanın sorabileceği sorular alfabetik; her birinde kısa cevap + ilgili kod satırları
#  • Arayüz sayfa sayfa: her sayfanın ve butonlarının kodu
#  • Tüm dosyalar: projedeki her kaynak dosya, istenen satıra gitme
# Kod SALT OKUNUR gösterilir: yalnızca dosyalar okunur, hiçbir dosyaya yazılmaz, düzenleme kutusu yoktur.
# Satır aralıkları sabit numara değil, fonksiyon adından (ast) ya da işaret satırından her açılışta yeniden
# bulunur; böylece kod değişse bile doğru yere gider.
# =====================================================================================
import ast, builtins, html, io, keyword, re, tokenize
from pathlib import Path
import streamlit as st

ROOT = Path(__file__).parent

# Gösterilen dosyalar (yalnızca bu liste okunur) ve kısa açıklamaları.
FILES = {
    "app.py": "Web arayüzü: tüm sayfalar, butonlar ve haritalar (Streamlit)",
    "core.py": "Arka uç: özellik okuma, tahmin, değer haritası, adil fiyat, veri yükleme, yeniden eğitim",
    "train_models.py": "Model eğitimi: Moran's I / LISA, 3 model, iç içe mekânsal CV, ayar, SHAP",
    "ui.py": "Görünüm: açılış animasyonu, başlık, menü ve tüm stiller",
    "config.py": "Proje kimliği (başlık, üyeler, danışman, uyarı) ve iki ayar",
    "code_viewer.py": "Bu sekme: salt okunur kod görüntüleyici",
    "build_backend.py": "GEE + OSM verisinden 15 bantlı yerel özellik rasterini üretir",
    "init_models.py": "Eğitilen modeli sürüm 1 olarak kaydeder, ilanları puanlar",
    "make_value_map.py": "30 m değer ve fiyat indeksi haritalarını (GeoTIFF/PNG) üretir",
    "scripts/osm_download.py": "OpenStreetMap katmanlarını indirir, mesafeleri hesaplar",
    "gee/00_study_area_sentinel2.js": "GEE: tarihli Sentinel-2 çalışma alanı görüntüsü",
    "gee/01_sentinel2_view.js": "GEE: Sentinel-2 görünümü + ilan noktaları",
    "gee/02_extract_features.js": "GEE: NDVI, NDBI, MNDWI, gece ışığı, yükseklik, eğim, yapılaşma çıkarımı",
    "requirements.txt": "Uygulama paketleri (sabit sürümler)",
    "requirements-training.txt": "Eğitim için ek paketler",
    ".streamlit/config.toml": "Tema ayarları",
}

# -------------------------------------------------------------------------------------
# SORULAR: (soru, kısa cevap, [(dosya, tür, ad, etiket), ...])
# tür: "func" = fonksiyon adı, "section" = işaret satırından başlayan bölüm,
#      "range" = (başlangıç işareti, bitiş işareti), "file" = dosyanın tamamı
# -------------------------------------------------------------------------------------
QA = [
    ("Adil, ucuz ya da pahalı kararı nasıl veriliyor?",
     "Model, ilanın konumundan ve bilgilerinden beklenen TL/m²'yi tahmin eder. **Oran = istenen birim fiyat / tahmin.** "
     "Oran 0,85'in altındaysa *Ucuz*, 1,15'in üstündeyse *Pahalı*, arasındaysa *Adil* (±%15, config.py). İlanlar puanlanırken "
     "her ilan, kendisini eğitimde **görmemiş** modelin (mekânsal çapraz doğrulama) tahminiyle karşılaştırılır; böylece model "
     "ilanın kendi fiyatını ezberlemiş olmaz.",
     [("core.py", "func", "classify", "Sınıflama kuralı"), ("core.py", "func", "score_listings", "Tüm ilanların puanlanması"),
      ("app.py", "section", "elif page == PAGES[2]:", "Adil fiyat sayfası ve 'Karşılaştır' butonu"),
      ("config.py", "range", "FAIR_TOLERANCE", None, "Tolerans ayarı")]),
    ("Arayüz tasarımı ve açılış animasyonu nasıl yapıldı?",
     "Ek kütüphane kullanılmadı: animasyonlar ve tasarım tamamen **CSS + SVG** ile `ui.py` içinde. Pusula logosu SVG; halkalar "
     "çizilerek, ibre dönerek gelir. Açılış ekranı `session_state` ile oturum başına bir kez gösterilir. Menü, Streamlit'in "
     "radyo butonlarının CSS ile 'hap' görünümüne çevrilmesidir.",
     [("ui.py", "func", "splash", "Açılış animasyonu"), ("ui.py", "func", "header", "Her sayfadaki başlık"),
      ("ui.py", "range", "CSS = \"\"\"", "def inject_css", "Tüm stiller (CSS)")]),
    ("Bir noktaya tıklayınca tahmin nasıl yapılıyor?",
     "Harita tıklanan koordinatı Python'a döndürür (`returned_objects=['last_clicked']`). Koordinat UTM'ye çevrilir ve yerel "
     "15 bantlı rasterden o noktanın özellikleri çift doğrusal interpolasyonla okunur. Bu özellikler + kenar çubuğundaki parsel "
     "bilgileri (m², imar, tapu, kimden) seçilen XGBoost modeline verilir; model log(TL/m²) döndürür, exp() ile TL/m²'ye çevrilir.",
     [("app.py", "section", "elif page == PAGES[1]:", "Harita sayfası"), ("app.py", "func", "show_map", "Tıklamanın geri dönmesi"),
      ("core.py", "func", "sample_features", "Noktadaki 15 özelliği okuma"), ("core.py", "func", "predict_point", "Tek nokta tahmini")]),
    ("Çapraz doğrulamayı neden mekânsal yaptınız?",
     "Moran's I yakın ilanların fiyatlarının benzer olduğunu gösterdi (p = 0,004). Veri rastgele bölünürse test ilanının "
     "yanındaki ilan eğitimde kalır ve doğruluk olduğundan **iyi görünür** (mekânsal sızıntı). Bu yüzden ilanları KMeans ile "
     "10 mekânsal bloğa ayırdık ve GroupKFold ile **bütün blokları** teste ayırdık: model hiç görmediği bölgede test edilir. "
     "Ayar da iç döngüde yapıldı (iç içe / nested CV), yani test verisi ne eğitimde ne ayarda kullanıldı.",
     [("train_models.py", "func", "cv", "İç içe mekânsal CV (eğitim)"), ("train_models.py", "func", "blocks", "Mekânsal bloklar"),
      ("core.py", "func", "block_cv", "Uygulamadaki mekânsal CV")]),
    ("Değer haritası (30 m) nasıl üretildi?",
     "Çalışma alanı 30 m hücrelere bölünmüş durumda (yerel raster). Her hücre için aynı **referans parsel** (ör. 936 m² tarla) "
     "varsayılıp sadece konum özellikleri değiştirilerek tahmin yapılır; böylece harita yalnızca **konumun** etkisini gösterir. "
     "Tahmin, bir ilana en çok 2,5 km uzaklıktaki hücrelerle sınırlı (veri olmayan yerlere ekstrapolasyon yapılmaz). "
     "Toplam ~880 bin hücre.",
     [("core.py", "func", "predict_grid", "Izgara tahmini"), ("core.py", "func", "study_mask", "2,5 km maske"),
      ("make_value_map.py", "file", None, "Haritayı dosyaya yazan betik")]),
    ("Eksik veriler (Emsal/KAKS, Gabari) ne yapıldı?",
     "İlanların 286/305'inde Emsal (KAKS), 299/305'inde Gabari boştu. Bu kadar eksik bir sütun modele özellik olarak konamaz; "
     "değer uydurmadık (veri tamamen bizim, elle toplandı). Yapılaşma hakkının etkisi **imar durumu** (Tarla, Konut, Villa …) "
     "üzerinden temsil edildi; senaryo sayfasındaki imar değişikliği de bunu kullanır.",
     [("train_models.py", "func", "load", "Modele giren sütunlar"),
      ("app.py", "section", "elif page == PAGES[5]:", "Senaryo sayfasındaki açıklama")]),
    ("Fiyat indeksi nedir, nasıl hesaplanıyor?",
     "**İndeks = 100 × hücre tahmini / çalışma alanı medyanı.** 100 tipik konum, 150 medyandan %50 pahalı, 70 medyandan %30 "
     "ucuz demektir. Haritada renk skalasının ortası (krem) indeks 100'dür.",
     [("core.py", "func", "to_index", "İndeks formülü"), ("app.py", "section", "elif page == PAGES[6]:", "Fiyat indeksi sayfası"),
      ("core.py", "func", "overlay_png", "Haritada renklendirme")]),
    ("Hangi modelleri karşılaştırdınız, neden XGBoost?",
     "Random Forest, XGBoost ve LightGBM iç içe mekânsal CV ile karşılaştırıldı. Seçim ölçütü log ölçeğinde RMSE: "
     "**XGBoost 0,698** (R² log 0,702), LightGBM 0,718 (0,684), RF 0,719 (0,684). Medyan tahmin (baseline) 1,328. "
     "XGBoost, önceden belirlenen ölçütte en düşük hatayı verdiği için seçildi; sığ ağaçlar (derinlik 3) ve L2 düzenlileştirme "
     "(reg_lambda 10) küçük veride aşırı öğrenmeyi önlüyor.",
     [("train_models.py", "func", "final", "Karşılaştırma ve seçim"), ("train_models.py", "func", "space", "Model tanımları")]),
    ("Hiper-parametre ayarı nasıl yapıldı?",
     "RandomizedSearchCV ile her model için **20 farklı ayar** denendi; katmanlar mekânsal bloklara göre (GroupKFold). "
     "Ölçüt log RMSE. Değerlendirmede ayar iç döngüde (3 katman), son modelde tüm veriyle (5 katman) yapıldı. "
     "Tüm denemeler `results/tuning_results_*.csv` dosyalarında.",
     [("train_models.py", "func", "tune", "Ayar fonksiyonu"), ("train_models.py", "func", "space", "Denenen değerler"),
      ("train_models.py", "func", "final", "Üç modelin ayar tablosu")]),
    ("İlan verisini nasıl topladınız?",
     "305 'Satılık Arsa' ilanı **18–19 Aralık 2026'da elle** toplandı (otomatik araç/kazıma kullanılmadı). Her ilan için "
     "fiyat, m², imar, tapu, kimden, ilan tarihi ve koordinat kaydedildi. İlan bağlantıları ve ilan numaraları gizlilik için "
     "GitHub'da değil, raporun ekinde. Kodda veri yalnızca okunur, hiçbir değer üretilmez.",
     [("core.py", "func", "load_listings", "İlan tablosunun okunması"), ("train_models.py", "func", "load", "Eğitim için hazırlanması")]),
    ("İmar, tapu gibi kategorik bilgiler modele nasıl giriyor?",
     "One-hot kodlama: her kategori ayrı bir 0/1 sütunu olur (ör. imar_durumu_Tarla). 10'dan az ilanda görülen değerler "
     "'Diger' grubunda toplanır; aksi halde model çok az örnekli kategoriyi ezberler.",
     [("train_models.py", "func", "load", "Eğitimde"), ("core.py", "func", "design", "Uygulamada"),
      ("core.py", "func", "group_levels", "Seyrek kategorilerin birleştirilmesi")]),
    ("Log dönüşümü neden kullanıldı?",
     "Birim fiyatlar çok çarpık: çoğu ilan birkaç bin TL/m² iken bazıları 50 bin TL/m²'nin üstünde. Model **log(TL/m²)** "
     "tahmin edince uç değerler eğitimi domine etmez ve hata oransal (yüzde gibi) olur. Sonuçlar exp() ile TL/m²'ye çevrilir.",
     [("train_models.py", "func", "load", "Hedefin log alınması"), ("core.py", "func", "metrics", "Geri dönüşüm ve ölçütler")]),
    ("Model doğruluğu ne kadar?",
     "İç içe mekânsal CV ile: **R² (log) = 0,70**, medyan mutlak hata ≈ **660 TL/m²**, RMSE ≈ 9.443 TL/m² (uygulamadaki sürüm 1'in "
     "mekânsal CV'si: R² log 0,71, medyan hata ≈ 760 TL/m²). TL/m² cinsinden R² düşük (~0,17) çünkü birkaç çok pahalı ilan RMSE'yi büyütüyor; tipik hatayı medyan mutlak hata daha iyi "
     "gösterir. Model, medyan tahmininden (baseline) açıkça iyi. Sonuçlar yönlendiricidir, resmi ekspertiz değildir.",
     [("train_models.py", "func", "metrics", "Ölçütler"), ("core.py", "func", "block_cv", "Uygulamada doğruluk ölçümü")]),
    ("Model sürümleri nasıl tutuluyor?",
     "Her yeniden eğitimde yeni dosya `models/model_vN.joblib` oluşur ve `models/versions.json`'a tarih, ilan sayısı ve "
     "CV doğruluğu yazılır; eski ilan tablosu yedeklenir. Uygulama her zaman son sürümü kullanır, sürümler 'Veri ve model' "
     "sayfasında tablo halinde görünür.",
     [("core.py", "func", "retrain", "Yeni sürümün kaydı"), ("core.py", "func", "versions", "Sürüm listesi"),
      ("init_models.py", "file", None, "Sürüm 1")]),
    ("Modeli yeni veriyle nasıl güncelliyorsunuz?",
     "Veri ve model sayfasında şablona uygun CSV/GeoJSON yüklenir → doğrulanır → 'Modeli güncelle' butonuna basılır. "
     "Yeni ilanlara özellikler yerel rasterden eklenir, eski + yeni veriyle mekânsal CV yapılır, yeni model eğitilip yeni "
     "sürüm olarak kaydedilir. Önce/sonra doğruluk, medyan değer ve güncel harita gösterilir; diğer sayfalar da yeni modeli kullanır.",
     [("app.py", "section", "elif page == PAGES[7]:", "Yükleme sayfası ve butonlar"), ("core.py", "func", "retrain", "Yeniden eğitim"),
      ("core.py", "func", "build_rows", "Özelliklerin eklenmesi")]),
    ("Moran's I ve LISA ne gösteriyor?",
     "Global Moran's I (log birim fiyat) = **0,331, z = 12,35, p = 0,001**: fiyatlar mekânsal olarak belirgin biçimde kümeleniyor "
     "(komşuluk: en yakın 8 ilan, 999 permütasyon). LISA yerel kümeleri gösterir: 46 High-High (pahalı küme), 43 Low-Low, "
     "12 High-Low, 10 Low-High, 194 anlamsız. Bu sonuç mekânsal CV kullanmamızın gerekçesidir.",
     [("train_models.py", "func", "moran", "Moran's I ve LISA")]),
    ("Özellikler (NDVI, gece ışığı, mesafeler) nereden geldi?",
     "**Google Earth Engine:** Sentinel-2 (NDVI, NDBI, MNDWI; son 1 yılın bulutsuz medyanı), NOAA VIIRS gece ışığı, SRTM "
     "yükseklik ve eğim, ESA WorldCover yapılaşma, JRC GHSL yapılaşma artışı. **OpenStreetMap:** merkez, ana yol, durak, okul, "
     "hastane, park ve suya mesafe. Hepsi 30 m'lik tek bir yerel rasterde birleştirildi; uygulama çalışırken dış servise bağlanmaz.",
     [("gee/02_extract_features.js", "file", None, "GEE özellik çıkarımı"), ("scripts/osm_download.py", "file", None, "OSM mesafeleri"),
      ("build_backend.py", "file", None, "Yerel 15 bantlı raster")]),
    ("Özellik önemleri (SHAP) ne diyor?",
     "SHAP her tahmini özellik katkılarına ayırır. En önemliler: **alan (m²)** (büyük parselde birim fiyat düşer), **toplu "
     "taşıma durağına mesafe**, **gece ışıkları**, **imar = Tarla**, imar = Konut, hastaneye ve merkeze mesafe. "
     "Yani konum ve erişilebilirlik, alan ve imardan sonra en belirleyici etkenler.",
     [("train_models.py", "range", "ex = shap.TreeExplainer", "meta = {", "SHAP hesabı ve grafikleri")]),
    ("Senaryo analizi nasıl çalışıyor?",
     "İki tür var. **Yeni tesis:** seçili noktaya metro/park/okul vb. eklenir; 3 km'lik pencerede her hücrenin o tesise "
     "mesafesi güncellenir, model önce ve sonra tahmin eder, fark % olarak haritada gösterilir. **İmar değişikliği:** seçilen "
     "yarıçapta imar ör. Tarla → Konut alınarak tahmin tekrarlanır. Bu bir model simülasyonudur, nedensellik iddiası değildir.",
     [("app.py", "section", "elif page == PAGES[5]:", "Senaryo sayfası"), ("core.py", "func", "predict_grid", "Önce/sonra tahmin")]),
    ("Sentinel-2 görüntüsünü nasıl aldınız, tarihi ne?",
     "Google Earth Engine'de son 90 günün %20'den az bulutlu Sentinel-2 L2A görüntüleri arasından en az bulutlu **tek tarih** "
     "seçildi ve yalnızca o tarihin görüntüsü kullanıldı: **5 Ekim 2026**. Tarih haritanın üstüne yazıldı "
     "(results/sentinel2_study_area.png).",
     [("gee/00_study_area_sentinel2.js", "range", "var pts = ee.FeatureCollection(DATA", "__EOF__", "Tarihli görüntü betiği")]),
    ("Sistem internetsiz ve harici API olmadan nasıl çalışıyor?",
     "Uydu ve OSM verileri **önceden** indirilip tek bir yerel rastere (data/features_stack.tif) dönüştürüldü; model de yerel "
     "dosyada. Uygulama çalışırken GEE, Google Maps vb. hiçbir servise istek atmaz. Kenar çubuğundaki 'Çevrimiçi altlık' "
     "kapatılırsa arka plan haritası da kalkar, her şey yine çalışır.",
     [("core.py", "func", "stack", "Yerel raster"), ("core.py", "func", "sample_features", "Yerelden özellik okuma"),
      ("build_backend.py", "file", None, "Rasterin üretimi")]),
    ("Tahmin neden yalnızca ilanların yakınında yapılıyor?",
     "Model yalnızca ilan olan yerlerden öğrenebilir. İlanlardan çok uzak (ör. dağlık, ormanlık) alanlara tahmin yapmak "
     "ekstrapolasyon olur ve güvenilmez. Bu yüzden harita, bir ilana en çok **2,5 km** uzaklıktaki hücrelerle sınırlandı.",
     [("core.py", "func", "study_mask", "Maske"), ("config.py", "range", "MASK_RADIUS_M", None, "Yarıçap ayarı")]),
    ("Uygulamada sayfalar arasında nasıl geçiliyor?",
     "Üstteki menü Streamlit'in radyo butonudur, CSS ile 'hap' butonlara dönüştürüldü. Ana sayfadaki kartlar `go()` "
     "fonksiyonuyla menünün değerini değiştirir. Streamlit her tıklamada betiği yeniden çalıştırır, seçili sayfanın bloğu çizilir.",
     [("app.py", "range", "PAGES = [", "# ======", "Menü"), ("app.py", "section", "if page == PAGES[0]:", "Ana sayfa kartları")]),
    ("Yüklenen dosya nasıl doğrulanıyor?",
     "Sırayla: zorunlu sütunlar var mı, sayısal alanlar gerçekten sayı mı (Türkçe '2.500.000' / '38,65' biçimi de okunur), "
     "özellikler makul aralıkta mı, koordinat çalışma alanında mı, m² ve fiyat pozitif mi, kategoriler boş mu, birim fiyat "
     "olağandışı mı. Hata varsa satır numarasıyla mesaj gösterilir ve model değişmez.",
     [("core.py", "func", "validate_upload", "Doğrulama"), ("core.py", "func", "to_number", "Türkçe sayı biçimi"),
      ("core.py", "func", "read_upload", "CSV / GeoJSON okuma")]),
    ("Hangi sonuçlar indirilebiliyor, QGIS'te açılır mı?",
     "Evet. İlan değerleme tablosu (CSV), ilan katmanı (GeoJSON), 30 m tahmini değer ve fiyat indeksi rasterleri (GeoTIFF, "
     "EPSG:32635) ve model sürüm bilgisi (JSON). GeoTIFF ve GeoJSON doğrudan QGIS/ArcGIS'te açılır.",
     [("app.py", "section", "elif page == PAGES[8]:", "İndirme butonları"), ("core.py", "func", "geotiff_bytes", "GeoTIFF üretimi")]),
]

# Arayüz sayfa sayfa: (sayfa adı, açıklama, hedefler)
PAGE_CODE = [
    ("🏠 Ana sayfa", "Özet sayılar, hızlı erişim kartları (butonlar), nasıl çalışır ve ilan haritası.",
     [("app.py", "section", "if page == PAGES[0]:", "Ana sayfa"), ("ui.py", "func", "hero", "Üstteki tanıtım alanı")]),
    ("🗺️ Harita", "Haritaya tıkla, noktanın tahmini değerini gör.",
     [("app.py", "section", "elif page == PAGES[1]:", "Harita sayfası"), ("app.py", "func", "point_picker", "Nokta seçimi"),
      ("core.py", "func", "predict_point", "Tahmin")]),
    ("⚖️ Adil fiyat", "İstenen fiyat ile model tahminini karşılaştırma ('Karşılaştır' butonu).",
     [("app.py", "section", "elif page == PAGES[2]:", "Adil fiyat sayfası"), ("core.py", "func", "classify", "Sınıflama")]),
    ("🔎 İlan arama", "Bütçe, alan ve imara göre en avantajlı 20 ilan.",
     [("app.py", "section", "elif page == PAGES[3]:", "İlan arama sayfası")]),
    ("🧭 Filtre", "İmar ve değer sınıfına göre süzme, grafikler.",
     [("app.py", "section", "elif page == PAGES[4]:", "Filtre sayfası")]),
    ("🧪 Senaryo", "Yeni tesis ya da imar değişikliği simülasyonu ('Senaryoyu çalıştır' butonu).",
     [("app.py", "section", "elif page == PAGES[5]:", "Senaryo sayfası"), ("core.py", "func", "predict_grid", "Önce/sonra tahmin")]),
    ("📊 Fiyat indeksi", "30 m indeks haritası (medyan = 100).",
     [("app.py", "section", "elif page == PAGES[6]:", "Fiyat indeksi sayfası"), ("core.py", "func", "to_index", "İndeks"),
      ("core.py", "func", "overlay_png", "Renkli katman")]),
    ("⬆️ Veri ve model", "Şablon indirme, dosya yükleme, doğrulama, 'Modeli güncelle' butonu, sürümler.",
     [("app.py", "section", "elif page == PAGES[7]:", "Yükleme sayfası"), ("core.py", "func", "validate_upload", "Doğrulama"),
      ("core.py", "func", "retrain", "Yeniden eğitim")]),
    ("⬇️ İndir", "CSV, GeoJSON, GeoTIFF ve JSON indirme butonları.",
     [("app.py", "section", "elif page == PAGES[8]:", "İndirme sayfası"), ("core.py", "func", "geotiff_bytes", "GeoTIFF")]),
    ("ℹ️ Hakkında", "Yöntem, doğruluk tabloları, Moran's I, SHAP, LISA ve Sentinel-2 görselleri.",
     [("app.py", "section", "elif page == PAGES[9]:", "Hakkında sayfası")]),
    ("💻 Kodlar", "Bu sekme.", [("code_viewer.py", "func", "render", "Kod görüntüleyici")]),
    ("Ortak: başlık, açılış animasyonu, menü", "Her sayfada görünen parçalar.",
     [("ui.py", "func", "header", "Başlık (üyeler, danışman, uyarı)"), ("ui.py", "func", "splash", "Açılış animasyonu"),
      ("app.py", "range", "PAGES = [", "# ======", "Menü")]),
    ("Ortak: kenar çubuğu (referans parsel)", "Haritaların hangi parsel tipi için hesaplandığı.",
     [("app.py", "range", "with st.sidebar:", "REF = dict(", "Kenar çubuğu")]),
    ("Ortak: harita yardımcıları", "Altlıklar, lejant, ilan noktaları, tam ekran.",
     [("app.py", "func", "base_map", "Harita ve altlıklar"), ("app.py", "func", "add_listings", "İlan noktaları"),
      ("app.py", "func", "add_overlay", "Değer katmanı ve lejant")]),
]

TR_ALPHABET = "abcçdefgğhıijklmnoöprsştuüvyz"


def tr_key(s):
    """Türkçe alfabetik sıralama anahtarı (Ç, Ğ, İ, Ö, Ş, Ü doğru yerde)."""
    s = s.replace("I", "ı").replace("İ", "i").lower()
    return [TR_ALPHABET.index(ch) if ch in TR_ALPHABET else 100 + ord(ch) for ch in s]


def read(rel):
    """Dosyayı okur; yalnızca FILES listesindeki dosyalara izin verilir (salt okunur)."""
    assert rel in FILES, rel
    return (ROOT / rel).read_text(encoding="utf-8")


def _up(lines, i):
    """Başlangıcı, hemen üstündeki açıklama (#, //) ve dekoratör (@) satırlarını da içine alacak şekilde yukarı taşır."""
    while i > 0 and lines[i - 1].strip().startswith(("#", "//", "@")):
        i -= 1
    return i


def locate(target):
    """Hedefi (dosya, tür, ad, [bitiş], etiket) satır aralığına çevirir: (ilk satır, son satır), 1'den başlar."""
    rel, kind, name = target[0], target[1], target[2]
    lines = read(rel).split("\n")
    if kind == "file":
        return 1, None
    if kind == "func":
        for node in ast.walk(ast.parse("\n".join(lines))):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                start = min([node.lineno] + [d.lineno for d in node.decorator_list]) - 1
                return _up(lines, start) + 1, node.end_lineno
        raise LookupError(name)
    start = next(i for i, l in enumerate(lines) if name in l)
    if kind == "section":  # bölüm: o satırdaki ifadenin (if/elif bloğu ya da komut) bittiği satıra kadar (ast ile)
        end = None
        if rel.endswith(".py"):
            for node in ast.walk(ast.parse("\n".join(lines))):
                if isinstance(node, ast.stmt) and node.lineno == start + 1:
                    e = node.body[-1].end_lineno if isinstance(node, ast.If) else node.end_lineno
                    end = max(end or 0, e)
        if end is None:
            end = next((j for j in range(start + 1, len(lines))
                        if lines[j] and not lines[j][0].isspace() and not lines[j].startswith(("elif", "else"))), len(lines))
    else:                  # range: bitiş işaretine kadar (yoksa dosya sonu)
        stop = target[3]       # None = yalnızca o satır; "__EOF__" = dosya sonuna kadar
        end = start + 1 if stop is None else next(
            (j for j in range(start + 1, len(lines)) if lines[j].strip().startswith(stop)), len(lines))
    while end > start + 1 and not lines[end - 1].strip():
        end -= 1
    return _up(lines, start) + 1, end


def label(target):
    return target[-1]


# ------------------------------------------------------------------ renklendirme (salt HTML; dosyaya yazmaz)
_FSTR = {getattr(tokenize, n) for n in ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END") if hasattr(tokenize, n)}
_BUILTINS = set(dir(builtins))
_JS = re.compile(r"(?P<s>'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")|(?P<c>//.*$)|(?P<n>\b\d+(?:\.\d+)?\b)|"
                 r"(?P<k>\b(?:var|function|return|if|else|new|true|false|null)\b)")
_HASH = re.compile(r"(?P<s>'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")|(?P<c>#.*$)|(?P<n>\b\d+(?:\.\d+)?\b)")


def _classes_py(src, lines):
    """Python kodunu tokenize modülüyle parçalayıp her karaktere renk sınıfı atar."""
    cls = [[None] * len(l) for l in lines]

    def mark(a, b, c):
        for r in range(a[0], b[0] + 1):
            if r - 1 >= len(cls): break
            row = cls[r - 1]; s = a[1] if r == a[0] else 0; e = b[1] if r == b[0] else len(row)
            for k in range(max(s, 0), min(e, len(row))): row[k] = c

    prev = None
    try:
        for t in tokenize.generate_tokens(io.StringIO(src).readline):
            c = None
            if t.type == tokenize.COMMENT: c = "c"
            elif t.type == tokenize.STRING or t.type in _FSTR: c = "s"
            elif t.type == tokenize.NUMBER: c = "n"
            elif t.type == tokenize.NAME:
                c = "k" if keyword.iskeyword(t.string) else "f" if prev in ("def", "class") else "b" if t.string in _BUILTINS else None
            if c: mark(t.start, t.end, c)
            if t.type == tokenize.NAME: prev = t.string
            elif t.type not in (tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT): prev = None
    except (tokenize.TokenError, SyntaxError, IndentationError):
        pass
    return cls


def _classes_re(lines, rx):
    """JS / TOML / TXT için düzenli ifade ile renk sınıfları."""
    cls = []
    for l in lines:
        row = [None] * len(l)
        for m in rx.finditer(l):
            for k in range(m.start(), m.end()): row[k] = m.lastgroup
        cls.append(row)
    return cls


def to_html(rel, hl=(None, None), goto=None, height=600):
    """Dosyayı satır numaralı, renkli, salt okunur HTML'e çevirir; hl aralığını vurgular ve oraya kaydırır."""
    src = read(rel); lines = src.split("\n")
    cls = (_classes_py(src, lines) if rel.endswith(".py")
           else _classes_re(lines, _JS if rel.endswith(".js") else _HASH))
    a, b = hl
    rows = []
    for i, (l, cl) in enumerate(zip(lines, cls), 1):
        out, k = [], 0
        while k < len(l):
            j = k
            while j < len(l) and cl[j] == cl[k]: j += 1
            seg = html.escape(l[k:j])
            out.append(f'<span class="{cl[k]}">{seg}</span>' if cl[k] else seg); k = j
        on = a is not None and a <= i <= (b or a)
        rows.append(f'<tr id="L{i}" class="{"hl" if on else ""}"><td class="ln">{i}</td><td class="cd">{"".join(out) or " "}</td></tr>')
    target = goto or a or 1
    return f"""<html><head><style>
body{{margin:0;background:#FBFAF7;font:13px/1.55 'Cascadia Code',Consolas,'JetBrains Mono',monospace;color:#1B2421}}
table{{border-collapse:collapse;width:100%}} td{{padding:0 10px;white-space:pre;vertical-align:top}}
.ln{{color:#A7B0AC;text-align:right;user-select:none;width:1%;border-right:1px solid #ECE7DE;position:sticky;left:0;background:inherit}}
tr.hl{{background:#FFF4D9}} tr.hl .ln{{color:#8A6A2A;font-weight:700;box-shadow:inset 3px 0 0 #E0B872}}
.c{{color:#1F6F5C;font-style:italic}} .s{{color:#A3542B}} .n{{color:#9C5A12}} .k{{color:#6B2E8C;font-weight:600}}
.f{{color:#1F6F5C;font-weight:700}} .b{{color:#2F64A0}}
</style></head><body><table>{''.join(rows)}</table>
<script>var e=document.getElementById('L{target}');if(e){{document.scrollingElement.scrollTop=Math.max(e.offsetTop-60,0);}}</script>
</body></html>"""


def show(target, height=600, key=""):
    """Bir hedefi gösterir: dosya adı, satır aralığı ve kayan, vurgulu kod."""
    rel = target[0]
    try:
        a, b = locate(target)
    except Exception:
        a, b = 1, None
    rng = f"satır {a}–{b}" if b else "dosyanın tamamı"
    st.markdown(f"`{rel}` · **{label(target)}** · {rng}")
    st.iframe(to_html(rel, (a, b) if b else (None, None)), height=height)  # yalnızca bizim dosyalarımız, html-escape'li


def _browser(items, key, sort):
    """Sol: aranabilir liste. Sağ: seçilen maddenin açıklaması ve kodu."""
    items = sorted(items, key=lambda x: tr_key(x[0])) if sort else items
    left, right = st.columns([2, 5], gap="large")
    with left:
        q = st.text_input("Ara", key=f"{key}_q", placeholder="ör. SHAP, senaryo, doğrulama")
        shown = [it for it in items if not q or q.lower() in (it[0] + it[1]).lower()]
        if not shown:
            st.info("Eşleşen madde yok."); return
        with st.container(height=640, key=f"{key}_list"):
            pick = st.radio("Madde", [it[0] for it in shown], key=f"{key}_pick", label_visibility="collapsed")
    it = next(x for x in shown if x[0] == pick)
    with right:
        st.markdown(f"#### {it[0]}")
        st.markdown(it[1])
        targets = it[2]
        names = [f"{t[0]} · {label(t)}" for t in targets]
        sel = st.radio("Kod", names, horizontal=True, key=f"{key}_t_{pick}", label_visibility="collapsed") if len(names) > 1 else names[0]
        show(targets[names.index(sel)], key=key)


def render():
    """'💻 Kodlar' sekmesi: üç alt sekme (Sorular A–Z, Arayüz sayfa sayfa, Tüm dosyalar)."""
    import ui
    ui.page_header("💻", "Kaynak kod", "Projenin tüm kodu salt okunur olarak burada. Bir soru ya da sayfa seçin: ilgili dosya "
                   "açılır, doğru satıra kayar ve satırlar sarıyla vurgulanır. Yeşil italik satırlar kodun Türkçe açıklamasıdır.")
    t1, t2, t3 = st.tabs(["❓ Sorular (A–Z)", "🖥️ Arayüz sayfa sayfa", "📁 Tüm dosyalar"])
    with t1:
        _browser(QA, "qa", sort=True)
    with t2:
        _browser(PAGE_CODE, "pg", sort=False)
    with t3:
        a, b = st.columns([3, 1])
        rel = a.selectbox("Dosya", list(FILES), format_func=lambda f: f"{f} — {FILES[f]}", key="cv_file")
        n = len(read(rel).split("\n"))
        line = b.number_input("Satıra git", 1, n, 1, key=f"cv_line_{rel}")
        st.caption(f"{n} satır · salt okunur")
        st.iframe(to_html(rel, (line, line) if line > 1 else (None, None), goto=line), height=680)
