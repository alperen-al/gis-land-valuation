"""Project identity shown on every page of the app. EDIT the member list before publishing."""
PROJECT_TITLE = "A GIS and ML-Based Land Parcel Valuation System for Decision Support"
COURSE = "CME434 Geographic Information Systems, Karabük University"
MEMBERS = [
    "Alperen Korkut (2210213055)",
    "Muhittin Cantürk (2210213001)",
    "Serra Özturhan (2210213039)",
]
SUPERVISOR = "Dr. Öğr. Üyesi Sohaib K. M. Abujayyab"
STUDY_AREA = "Yunusemre, Manisa (Türkiye)"
DISCLAIMER = ("Sonuçlar yalnızca yol göstericidir; lisanslı bir değerleme uzmanının hazırladığı "
              "resmi bir ekspertiz raporu değildir. / Results are guidance only and not an official "
              "appraisal by a licensed valuation expert.")
FAIR_TOLERANCE = 0.15   # +-15 % around the predicted price = "fair"
MASK_RADIUS_M = 2500    # predictions are only made within this distance of a training listing
