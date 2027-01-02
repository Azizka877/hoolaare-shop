# WhatsApp Business Cloud API — mise en service (feuille de route 3.2)

Le canal est piloté par l'environnement (W-1) : rien ne part tant que
`WHATSAPP_ACTIF` n'est pas vrai. Les deux templates ci-dessous sont
OBLIGATOIRES pour initier une conversation (W-3) : l'éditeur WhatsApp
Manager n'accepte que des variables **nommées** (lettres minuscules,
tirets bas, chiffres) et **jamais en tête ni en fin de modèle**.

## Les 2 templates (catégorie Utilitaire, langue Français — `fr`)

### maj_commande

Corps — texte exact :

```
Hoolaare Shop — {{titre}} :

{{detail}}

À bientôt, l'équipe Hoolaare Shop.
```

Exemples pour la revue Meta : `titre` = « Paiement confirmé »,
`detail` = « Votre commande CMD-20270101-00001 a été payée. Le vendeur
prépare votre colis. »

### litige

Corps — texte exact :

```
Hoolaare Shop — {{titre}} :

{{detail}}

Ouvrez votre espace « Litiges » sur le site pour échanger avec l'équipe.
```

Exemples : `titre` = « Litige ouvert », `detail` = « Un litige a été
ouvert sur votre commande CMD-20270101-00001. Notre équipe vous répond
sous 48 h. »

Règles : pas d'en-tête, pas de boutons, pas de pied de page — le backend
n'envoie que les deux variables de corps, chacune avec son
`parameter_name` (`titre`, `detail`).

## Variables d'environnement

| Variable | Rôle |
| --- | --- |
| `WHATSAPP_ACTIF` | `true` pour activer l'envoi |
| `WHATSAPP_TOKEN` | token **permanent** d'utilisateur système (le token de la page API Setup expire en moins de 24 h) |
| `WHATSAPP_PHONE_NUMBER_ID` | ID du numéro de téléphone (page API Setup de l'app) |
| `WHATSAPP_VERIFY_TOKEN` | exactement la même valeur que celle saisie dans la configuration webhook Meta |
| `WHATSAPP_API_VERSION` | version Graph API courante (ex. `v24.0`) |

Côté front : `NEXT_PUBLIC_WHATSAPP_NUMERO` (format wa.me — chiffres
uniquement, sans « + ») fait apparaître le bouton « Commander via
WhatsApp » sur les fiches produit.

## Webhook

`GET /api/v1/whatsapp/webhook/` — poignée de main Meta (challenge en
texte brut si `WHATSAPP_VERIFY_TOKEN` correspond) ; `POST` — réception
des événements journalisée, accusé 200 immédiat (Meta rediffuse sinon).
Le webhook ne modifie JAMAIS une commande : les confirmations de
paiement passent par PayDunya (RG-02).
