"""Aides de validation des entrées (CDC §14 : « validation stricte des
fichiers et des entrées »).

Le front React échappe déjà tout rendu (aucun dangerouslySetInnerHTML
dans le code — vérifié au lot 8) : la sanitisation ICI est la défense en
profondeur CÔTÉ DONNÉES — ce que l'on stocke est propre, quel que soit
le client qui un jour lira ces données (back-office, e-mail, app mobile,
export CSV).

Règles volontairement simples et auditable :
  - nettoyer_texte() : retire les balises HTML/script, les caractères de
    contrôle et borne la longueur — empêche d'INJECTER du HTML dans les
    champs libres (note vendeur, description, adresse…) ;
  - normaliser_telephone() : chiffres, « + », espaces et tirets seulement ;
  - ces helpers sont appelés dans les serializers métier.
"""

import re

BALISES = re.compile(r"<[^>]*>")
CONTROLES = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TELEPHONE = re.compile(r"[^0-9+\s\-().]")


def nettoyer_texte(valeur, *, longueur_max=1000):
    """Nettoie un texte libre : anti-XSS stocké + borne de longueur.

    Retourne une chaîne (str) — vide si l'entrée n'est pas du texte.
    """
    if not isinstance(valeur, str):
        return ""
    texte = CONTROLES.sub("", valeur)
    texte = BALISES.sub("", texte)
    texte = texte.strip()
    return texte[:longueur_max]


def normaliser_telephone(valeur):
    """Garde uniquement chiffres, « + » et séparateurs usuels ; borne à 25."""
    if not isinstance(valeur, str):
        return ""
    propre = TELEPHONE.sub("", valeur).strip()
    return propre[:25]
