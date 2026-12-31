# -*- coding: utf-8 -*-
"""Factures PDF des commandes (Niveau 2.6 — CDC « Factures et reçus »).

Pourquoi ReportLab plutôt que WeasyPrint : c'est un wheel PUR PYTHON —
il fonctionne partout sans bibliothèque native (Windows du développeur,
CI GitHub sans couche apt, image Docker slim de Northflank). Le gabarit
reproduit l'identité de marque : sarcelle/marine, tableau de lignes,
blocs acheteur/vendeur/paiement, mentions de séquestre.

Principes :
  - la facture est générée À LA DEMANDE (rien à stocker, rien à purger)
    mais son NUMÉRO est déterministe et stable :
    FACT-<année>-<id commande sur 5 chiffres> — deux téléchargements de
    la même commande donnent la même facture ;
  - elle n'existe que pour une commande PAYÉE (séquestre confirmé) —
    ni en attente de paiement, ni annulée ;
  - tout texte issu de saisies utilisateur est échappé avant rendu :
    les Paragraph de ReportLab interprètent <b>/<i>/<font>, du HTML cru
    serait donc exécuté comme balise — html.escape neutralise tout ;
  - le PDF n'embarque aucun secret : produits, montants, parties, canal
    de paiement — un reçu commercial, pas une page d'admin.
"""

import html
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .models import Order

# Statuts pour lesquels la facture a un sens : le paiement est confirmé
# (fonds sous séquestre) ou le parcours a déjà avancé. Un panier non
# payé n'est pas un achat ; une annulation n'a rien à facturer.
STATUTS_FACTURABLES = frozenset(
    {
        Order.Statut.PAYEE,
        Order.Statut.ACCEPTEE,
        Order.Statut.EN_PREPARATION,
        Order.Statut.EXPEDIEE,
        Order.Statut.LIVREE,
        Order.Statut.TERMINEE,
        Order.Statut.EN_LITIGE,
        Order.Statut.RETOURNEE,
    }
)

# Palette de marque (identique au front : globals.css).
SARCELLE = colors.HexColor("#0e7c7b")
MARINE = colors.HexColor("#122339")
GRIS = colors.HexColor("#64748b")
BORDURE = colors.HexColor("#e2e8f0")
FOND_GRIS = colors.HexColor("#f2f5f9")


def numero_facture(commande: Order) -> str:
    """Numéro unique et stable : FACT-<année>-<id sur 5 chiffres>."""
    return f"FACT-{commande.created_at:%Y}-{commande.pk:05d}"


def _fcfa(montant) -> str:
    """Format monétaire « 250 000 FCFA » (séparateur espace)."""
    entier = f"{int(montant):,}".replace(",", " ")
    return f"{entier} FCFA"


def _paiement_confirme(commande: Order):
    """Le paiement retenu sur la facture : le dernier CONFIRMÉ (le
    séquestre), pas les tentatives échouées ou annulées."""
    return (
        commande.paiements.filter(statut="confirmee")
        .order_by("-created_at")
        .first()
    )


def _echapper(texte: str) -> str:
    """Neutralise le HTML avant Paragraph (anti-injection de balises)."""
    return html.escape(str(texte or ""), quote=False)


def _parties(commande: Order) -> dict:
    """Lignes enrichies et boutiques concernées (nom + vendeur)."""
    lignes = list(
        commande.lignes.select_related(
            "product", "product__store", "product__store__seller"
        )
    )
    boutiques = {}
    for ligne in lignes:
        boutique = ligne.product.store
        boutiques.setdefault(boutique.slug, boutique)
    return {
        "lignes": lignes,
        "boutiques": list(boutiques.values()),
    }


def donnees_facture(commande: Order) -> dict:
    """Les données lisibles de la facture — source unique du gabarit et
    cible directe des tests (référence, lignes, parties, paiement)."""
    parties = _parties(commande)
    paiement = _paiement_confirme(commande)
    return {
        "numero": numero_facture(commande),
        "reference": commande.reference,
        "date": commande.created_at,
        "statut": commande.get_statut_display(),
        "acheteur": {
            "username": commande.buyer.username,
            "telephone": commande.telephone,
            "adresse": commande.adresse,
        },
        "boutiques": [
            f"{boutique.name} — {boutique.seller.username}"
            for boutique in parties["boutiques"]
        ],
        "lignes": [
            {
                "titre": ligne.titre,
                "variante": ligne.variante_nom,
                "boutique": ligne.product.store.name,
                "quantite": int(ligne.quantite),
                "prix_unitaire": ligne.prix_unitaire,
                "montant": ligne.prix_unitaire * ligne.quantite,
            }
            for ligne in parties["lignes"]
        ],
        "remise": (
            {
                "code": commande.coupon.code if commande.coupon else "coupon",
                "montant": commande.remise,
            }
            if commande.remise and commande.remise > 0
            else None
        ),
        "total": commande.total,
        "paiement": (
            {
                "reference": paiement.reference,
                "canal": paiement.get_canal_display(),
                "mode": paiement.get_mode_display(),
                "date": paiement.created_at,
            }
            if paiement
            else None
        ),
    }


def _carte(titre: str, contenu: str, styles: dict) -> list:
    """Une carte d'information : petit titre sarcelle + corps."""
    return [
        Paragraph(titre, styles["carte_titre"]),
        Spacer(1, 1.5 * mm),
        Paragraph(contenu, styles["carte"]),
    ]


def generer_facture_pdf(commande: Order) -> bytes:
    """Construit le PDF (ReportLab) et retourne les octets — prêt pour
    une HttpResponse application/pdf."""
    donnees = donnees_facture(commande)

    styles = {
        "marque": ParagraphStyle(
            "marque", fontName="Helvetica-Bold", fontSize=10, textColor=MARINE
        ),
        "titre": ParagraphStyle(
            "titre",
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=SARCELLE,
            spaceBefore=2,
            spaceAfter=4,
        ),
        "meta": ParagraphStyle(
            "meta", fontName="Helvetica", fontSize=8.5, textColor=GRIS, leading=11
        ),
        "carte_titre": ParagraphStyle(
            "carte_titre",
            fontName="Helvetica-Bold",
            fontSize=7.5,
            textColor=SARCELLE,
        ),
        "carte": ParagraphStyle(
            "carte", fontName="Helvetica", fontSize=8, leading=11
        ),
        "ligne": ParagraphStyle(
            "ligne", fontName="Helvetica", fontSize=8.5, leading=11
        ),
        "mention": ParagraphStyle(
            "mention",
            fontName="Helvetica",
            fontSize=8,
            leading=11.5,
            textColor=MARINE,
        ),
    }

    def pied_de_page(canvas, _document):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIS)
        canvas.drawCentredString(
            A4[0] / 2,
            10 * mm,
            "Hoolaare Shop — paiement sous séquestre : les fonds ne sont "
            "versés au vendeur qu'après validation de l'acheteur",
        )
        canvas.restoreState()

    paiement = donnees["paiement"]
    paiement_txt = (
        f"<b>{_echapper(paiement['reference'])}</b> — "
        f"{_echapper(paiement['canal'])} "
        f"(PayDunya {_echapper(paiement['mode'].lower())}), "
        f"le {paiement['date']:%d/%m/%Y à %H:%M} UTC<br/>"
        "Fonds protégés sous séquestre (RG-02)."
        if paiement
        else "Paiement confirmé (séquestre)."
    )
    acheteur = donnees["acheteur"]
    adresse_html = _echapper(acheteur["adresse"]).replace("\n", "<br/>")

    tampon = BytesIO()
    document = SimpleDocTemplate(
        tampon,
        pagesize=A4,
        topMargin=14 * mm,
        bottomMargin=20 * mm,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        title=donnees["numero"],
        author="Hoolaare Shop",
        subject=f"Facture commande {commande.reference}",
    )

    histoire = [
        Paragraph(
            "Hoolaare Shop — le marché qui rapproche acheteurs et vendeurs",
            styles["marque"],
        ),
        Paragraph("Facture " + donnees["numero"], styles["titre"]),
        Paragraph(
            f"Émise pour la commande <b>{_echapper(commande.reference)}</b>"
            f" · passée le {commande.created_at:%d/%m/%Y à %H:%M} UTC"
            f" · statut : {_echapper(donnees['statut'])}",
            styles["meta"],
        ),
        Spacer(1, 4 * mm),
        Table(
            [
                [
                    _carte(
                        "ACHETEUR",
                        f"{_echapper(acheteur['username'])}<br/>"
                        f"Téléphone de contact : {_echapper(acheteur['telephone'])}"
                        f"<br/>Livraison : {adresse_html}",
                        styles,
                    ),
                    _carte(
                        "VENDEUR(S)",
                        "<br/>".join(_echapper(b) for b in donnees["boutiques"])
                        or "—",
                        styles,
                    ),
                    _carte("PAIEMENT", paiement_txt, styles),
                ]
            ],
            colWidths=[62 * mm, 60 * mm, 64 * mm],
        ),
        Spacer(1, 4 * mm),
    ]
    histoire[-2].setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, BORDURE),
                ("INNERGRID", (0, 0), (-1, -1), 0.75, BORDURE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )

    # Tableau des lignes : entête marine, colonnes numériques alignées à
    # droite, boutique en sous-libellé gris sous chaque article.
    entete = ["Article", "Qté", "Prix unitaire", "Montant"]
    corps = [[*entete]]
    for ligne in donnees["lignes"]:
        variante = (
            " — " + _echapper(ligne["variante"]) if ligne["variante"] else ""
        )
        corps.append(
            [
                Paragraph(
                    _echapper(ligne["titre"]) + variante
                    + "<br/><font size=7 color='#64748b'>"
                    + _echapper(ligne["boutique"])
                    + "</font>",
                    styles["ligne"],
                ),
                str(ligne["quantite"]),
                _fcfa(ligne["prix_unitaire"]),
                _fcfa(ligne["montant"]),
            ]
        )
    if donnees["remise"]:
        sous_total_catalogue = donnees["total"] + donnees["remise"]["montant"]
        corps.append(["Sous-total catalogue", "", "", _fcfa(sous_total_catalogue)])
        corps.append(
            [
                f"Remise coupon {_echapper(donnees['remise']['code'])}"
                " (déjà déduite)",
                "",
                "",
                "- " + _fcfa(donnees["remise"]["montant"]),
            ]
        )
    corps.append(
        ["Total payé (séquestre)", "", "", _fcfa(donnees["total"])]
    )

    tableau = Table(
        corps,
        colWidths=[86 * mm, 14 * mm, 40 * mm, 46 * mm],
        repeatRows=1,
    )
    derniere = len(corps) - 1
    style_tableau = [
        ("BACKGROUND", (0, 0), (-1, 0), MARINE),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 8.5),
        ("FONTNAME", (0, derniere), (-1, derniere), "Helvetica-Bold"),
        ("TEXTCOLOR", (0, derniere), (-1, derniere), SARCELLE),
        ("LINEABOVE", (0, derniere), (-1, derniere), 1.5, SARCELLE),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, 1), (-1, -2), 0.5, BORDURE),
    ]
    if donnees["remise"]:
        style_tableau += [
            ("FONTSIZE", (0, derniere - 2), (-1, derniere - 2), 8),
            ("FONTSIZE", (0, derniere - 1), (-1, derniere - 1), 8),
            ("TEXTCOLOR", (0, derniere - 1), (-1, derniere - 1), GRIS),
        ]
    tableau.setStyle(TableStyle(style_tableau))
    histoire.append(tableau)
    histoire.append(Spacer(1, 5 * mm))

    mention = Table(
        [
            [
                Paragraph(
                    "Document généré automatiquement par Hoolaare Shop — "
                    "valable comme reçu d'achat. Les fonds ne sont versés au "
                    "vendeur qu'après la validation de la livraison par "
                    "l'acheteur (fenêtre d'inspection) ou à l'issue de la "
                    "résolution d'un éventuel litige (RG-04, RG-05).",
                    styles["mention"],
                )
            ]
        ],
        colWidths=[186 * mm],
    )
    mention.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), FOND_GRIS),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    histoire.append(mention)

    document.build(histoire, onFirstPage=pied_de_page, onLaterPages=pied_de_page)
    return tampon.getvalue()
