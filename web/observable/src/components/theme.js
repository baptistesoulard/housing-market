// GÉNÉRÉ par web/export/theme.py — NE PAS ÉDITER À LA MAIN.
// Source de vérité : web/theme.json  ·  régénérer : python web/export/web_export.py
export const THEME = {
  "brand": {
    "bg": "#FCFBF7",
    "surface": "#F5F2EB",
    "ink": "#1F2A3C",
    "accent": "#C2410C",
    "blue": "#1F78B4",
    "green": "#388E3C"
  },
  "series": {
    "ink": "#1F2A3C",
    "blue": "#1F78B4",
    "green": "#388E3C",
    "violet": "#6A4C93",
    "gold": "#B07D10"
  },
  "donnees": {
    "realise": "#1F2A3C",
    "prevision": "#C2410C",
    "fourchette": "#C2410C",
    "comparaison": "#8A94A6"
  },
  "status": {
    "up": {
      "fg": "#155A8A",
      "bg": "#E8F1F9",
      "dot": "#1F78B4"
    },
    "flat": {
      "fg": "#3D4757",
      "bg": "#EEF0F3",
      "dot": "#5B6576"
    },
    "down": {
      "fg": "#A3360F",
      "bg": "#FBECE6",
      "dot": "#B23A12"
    },
    "unknown": {
      "fg": "#4A5568",
      "bg": "#F1F2F4",
      "dot": "#8A94A6"
    }
  },
  "verdict": {
    "repli": "#7B2146"
  },
  "delta": {
    "positive": "#155A8A",
    "negative": "#A3360F",
    "neutral": "#3D4757"
  },
  "ui": {
    "link": "#1557A8",
    "subtle": "#4A5568",
    "muted": "#4A5568",
    "rule": "#B7BFCB",
    "greyLine": "#8A94A6",
    "border": "#E5E0D6",
    "borderLight": "#F0ECE4",
    "papier": "#FFFFFF",
    "papierBord": "#E3DED3"
  },
  "font": {
    "sans": "\"Source Sans 3\", \"Segoe UI\", Tahoma, Geneva, Verdana, sans-serif",
    "serif": "\"Source Serif 4\", Georgia, \"Times New Roman\", serif"
  },
  "bandeau": {
    "realise": "#1F2A3C",
    "prevision": "#C2410C",
    "fourchette": "#C2410C",
    "grille": "#E3E6EB",
    "texte": "#4A5568"
  },
  "carte": {
    "sequentielle": [
      "#91b7de",
      "#76a0cb",
      "#5c89b8",
      "#4173a5",
      "#265d92",
      "#00487f",
      "#00326c"
    ],
    "divergente": [
      "#952c00",
      "#be6b4d",
      "#e5a691",
      "#d9dde3",
      "#91b7de",
      "#4d82b7",
      "#004e90"
    ],
    "sans_donnee": "#C9C2B4",
    "contour": "#FFFFFF",
    "cadre": "#D9D1C1",
    "socle": "#D6CCB8",
    "hachures_fond": "#F4F1EA"
  }
};

export const {brand, series, donnees, status, delta, ui, carte, bandeau} = THEME;

// Rampe catégorielle dans son ordre d'assignation (jamais cyclée).
export const SERIES_ORDER = [series.ink, series.blue, series.green, series.violet, series.gold];
