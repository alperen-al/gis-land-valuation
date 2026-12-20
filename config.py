"""Project identity shown on every page of the app. EDIT the member list before publishing."""
# config.py — PROJE KİMLİĞİ VE AYARLAR
# Uygulamanın her sayfasındaki başlık, ders, grup üyeleri, danışman ve uyarı metni buradan gelir
# (ödev şartı: proje adı, üyeler ve danışman her sayfada görünmeli). İki sayısal ayar da burada tutulur.
PROJECT_TITLE = "A GIS and ML-Based Land Parcel Valuation System for Decision Support"
COURSE = "CME434 Geographic Information Systems, Karabük University"
# Grup üyeleri (ad soyad + öğrenci numarası).
MEMBERS = [
    "Alperen Korkut (2210213055)",
    "Muhittin Cantürk (2210213001)",
    "Serra Özturhan (2210213039)",
]
SUPERVISOR = "Dr. Öğr. Üyesi Sohaib K. M. Abujayyab"
STUDY_AREA = "Yunusemre, Manisa (Türkiye)"
# Her sayfada gösterilen yasal uyarı: sonuçlar resmi ekspertiz raporu değildir.
DISCLAIMER = ("Sonuçlar yalnızca yol göstericidir; lisanslı bir değerleme uzmanının hazırladığı "
              "resmi bir ekspertiz raporu değildir. / Results are guidance only and not an official "
              "appraisal by a licensed valuation expert.")
# Adil fiyat toleransı: istenen fiyat model tahmininin ±%15'i içindeyse 'Adil' sayılır
# (altı 'Ucuz', üstü 'Pahalı'). Arayüzdeki 'Adil fiyat' sayfasında kullanıcı bunu değiştirebilir.
FAIR_TOLERANCE = 0.15   # +-15 % around the predicted price = "fair"
# Tahmin maskesi: değer haritası yalnızca bir ilana en çok 2,5 km uzaklıktaki hücrelerde üretilir;
# verinin olmadığı uzak yerlere tahmin yapmak (ekstrapolasyon) güvenilir olmaz.
MASK_RADIUS_M = 2500    # predictions are only made within this distance of a training listing
