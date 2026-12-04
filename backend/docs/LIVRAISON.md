# Livraison protégée — OTP de remise, fenêtre d'inspection, reversement

**Lot 9 — Hoolaare Shop** (CDC §5.1, §8, §9, §10, §11, §12, §13.1, §14)

Ce document décrit le lot 9 : l'expédition des commandes payées, le
**code de remise à usage unique (OTP)**, la **fenêtre d'inspection** de
l'acheteur et le **reversement des fonds au vendeur**. Il fait suite à
`PAIEMENT.md` (lot 8) : le paiement est confirmé côté serveur, la
commande est « payée — fonds protégés » — le lot 9 couvre tout ce qui
se passe **après**.

---

## 1. Flux complet (CDC §5.1)

```
Paiement confirmé (lot 8)      commande : payée — fonds protégés
        │
        ▼
Vendeur : « Expédier »          livraison : prise_en_charge
        │                       commande  : expédiée
        │                       OTP 6 chiffres généré (haché en base,
        │                       visible par l'ACHETEUR seul)
        ▼
Vendeur : transit → arrivée → présentée   (chaîne CDC §11)
        │
        ▼
Remise : l'acheteur COMMUNIQUE son code, le vendeur le SAISIT
        │                       livraison : livrée — preuve OTP vérifiée
        │                       commande  : livrée
        │                       fenêtre d'inspection armée (48 h)
        ▼
Fenêtre d'inspection (CDC §5.1)
        ├── acheteur confirme la conformité ──────────┐
        └── fenêtre expirée sans contestation ────────┤
                                                      ▼
                                        Reversement demandé au prestataire
                                        (RG-04, RG-06 — idempotent)
                                                      │
                                                      ▼
                                        Reversement confirmé (simulation)
                                        commande : terminée
```

Sorties d'exception (RG-05) : `echec`, `refusee`, `retour_expediteur`
— le colis n'est pas remis, le reversement ne part JAMAIS ; le
remboursement sera traité par le lot litiges (lot 10). Une commande
`en_litige` bloque le reversement : statut livraison `bloque_litige`.

## 2. Ce que le lot 9 installe

### Backend — app `apps/shipments/` (squelette prévu dès le lot 7)

| Fichier | Contenu |
| --- | --- |
| `models.py` | `Livraison` (statuts CDC §11 distincts, RG-08), `EvenementSuivi` (journal immuable : date, heure, acteur, preuve), `Reversement` (CDC §12 : Payout), `EvenementReversement` |
| `services.py` | Toutes les décisions : transitions idempotentes sous `select_for_update` (RG-06), OTP haché + verrouillage, fenêtre d'inspection, reversement |
| `serializers.py` | Entrées validées (code = regex `^\d{6}$`, rien d'autre ne passe), sorties sans l'empreinte OTP |
| `api/views.py` | Routes fines — acheteur, vendeur, jamais l'inverse |
| `admin.py` | Supervision ; journaux en LECTURE SEULE (RG-06, §10) |
| `migrations/0001_initial.py` | Migration prête — **pas de `makemigrations`** |
| `management/commands/expirer_inspections.py` | `python manage.py expirer_inspections` : ferme les fenêtres expirées (tâche périodique, idempotente) |

### Frontend (Next 16 App Router, TanStack Query)

| Fichier | Contenu |
| --- | --- |
| `app/commandes/[reference]/page.tsx` | **NOUVELLE page de suivi** : chronologie de livraison, code de remise (affiché une fois), fenêtre d'inspection avec décompte, badge de reversement |
| `components/vendeur/PanneauLivraisons.tsx` | File « à expédier » (avec adresse de remise), chaîne de progression, saisie du code de remise |
| `hooks/useLivraison.ts` | État serveur `['livraison', ref]` — polling 8 s tant que le colis voyage |
| `lib/api.ts`, `types/index.ts` | Client + types miroirs des sérialiseurs |
| `app/commandes/page.tsx` | Bouton « Suivre la livraison » dès la commande payée |
| `app/paiement/[reference]/page.tsx` | Après confirmation : « Suivre ma livraison » |

## 3. API (base : `/api/v1/shipments/`)

| Route | Acteur | Effet |
| --- | --- | --- |
| `GET commande/<ref>/` | acheteur **ou** vendeur | Détail livraison + journal (404 générique si étranger) |
| `GET a-expedier/` | vendeur | Commandes payées de SES boutiques, pas encore expédiées (adresse de remise incluse) |
| `GET vendeur/` | vendeur | Livraisons portées par ce vendeur |
| `POST commande/<ref>/expedier/` | vendeur | Crée la livraison (idempotent), passe la commande « expédiée », émet le 1er OTP |
| `POST commande/<ref>/transition/` | vendeur | `{statut}` parmi `en_transit / arrivee / presentee / echec / refusee / retour_expediteur` — **« livrée » y est REFUSÉE** |
| `POST commande/<ref>/otp/verifier/` | vendeur | `{code}` — la SEULE voie vers « livrée » (RG-07) |
| `POST commande/<ref>/otp/regenerer/` | acheteur | Nouveau code, renvoyé **une seule fois** ; l'ancien est invalidé, le verrou levé |
| `POST commande/<ref>/inspection/confirmer/` | acheteur | Conformité confirmée → reversement demandé immédiatement |

Throttling dédié (CDC §14) : `livraison : 60/min`, `otp_remise : 10/min`
+ écrans globaux existants (`anon`, `user`).

## 4. Le code de remise (OTP) — sécurité

**Cycle de vie.** Généré à l'expédition (6 chiffres, `secrets.randbelow`
— générateur cryptographique), valable 24 h, régénérable par l'acheteur
à volonté. Il vaut « signature » de la remise : l'acheteur le donne au
vendeur **seulement quand il a le colis en main**.

**Stockage.** JAMAIS en clair : seule l'empreinte `SHA-256` est en base,
salée par la RÉFÉRENCE de la livraison (`hoolaare-otp:<ref>:<code>`) —
les empreintes ne sont pas réutilisables entre colis (pas de table
arc-en-ciel transverse). La comparaison se fait en temps constant
(`hmac.compare_digest`).

**Affichage unique.** Comme un SMS : le code n'est renvoyé qu'UNE fois,
dans la réponse de génération/régénération. Aucune route ne le relit ;
si l'acheteur le perd, il régénère (l'ancien code meurt). Le front ne
le met PAS en cache TanStack — il vit dans l'état de la page.

**Anti brute force (CDC §14), trois couches :**

| Couche | Réglage | Effet |
| --- | --- | --- |
| Throttle DRF | `otp_remise : 10/min` par IP+utilisateur | Écrêtage immédiat des rafales |
| Compteur en BASE | 5 codes erronés → verrou 15 min (`otp_verrouille_le`) | Survit aux redémarrages, non contournable en vidant un cache ; chaque échec est journalisé (`otp_echec`, `otp_verrouille`) |
| Régénération acheteur | invalide le code + remet le compteur à zéro | Un attaquant qui verrouille la ligne ne peut pas empêcher la remise légitime |

**Aucune fuite d'information.** Mauvais code → « Code de remise
incorrect. » (pas de détail exploitable) ; routes étrangères → 404/403
génériques ; l'existence des commandes d'autrui ne fuit pas.

**RG-07 appliqué côté serveur.** `transition/` refuse explicitement
« livrée » : sans la preuve OTP, le vendeur ne peut pas déclarer un
colis remis — la confirmation unilatérale du vendeur est impossible
(CDC §8 : « empêcher la confirmation de livraison par le seul vendeur
lorsque le processus exige une preuve indépendante »).

## 5. Fenêtre d'inspection et reversement

- À la remise, la fenêtre est armée : `fenetre_expire_le = remise + 48 h`
  (réglable : `LIVRAISONS_FENETRE_HEURES`, cf. `settings/base.py`).
- L'acheteur peut confirmer la conformité à tout moment pendant la
  fenêtre → reversement immédiat.
- Sinon `python manage.py expirer_inspections` (à mettre dans un cron /
  Celery Beat en production) ferme les fenêtres expirées et demande le
  reversement. **Idempotent** : relancé, il ne change rien (RG-06).
- RG-05 : commande `en_litige` → statut `bloque_litige`, AUCUN
  reversement créé. Le lot 10 (litiges) débloquera selon la décision.
- RG-01/04 : le montant du reversement est TOUJOURS relu de
  `commande.total` en base — jamais d'une entrée client ; un écart de
  montant est refusé et journalisé.
- **Reversement = simulation au MVP.** Même contrat que le paiement
  (lot 8) : le statut `confirme` est posé par une confirmation simulée,
  journalisée dans `EvenementReversement`. Le transfert réel PayDunya
  (séquestre) reste contractualisé hors MVP — statuts en place,
  branchement après confirmation écrite du prestataire et avis
  juridique UEMOA.
- Après reversement confirmé, la commande passe « terminée » (CDC §11).

## 6. Découpe statutaire (RG-08)

Trois statuts DISTINCTS, synchronisés uniquement par des transitions
explicites — jamais déduits l'un de l'autre :

| Objet | Statuts |
| --- | --- |
| Commande (`apps/orders`) | en_attente_paiement → payée → expédiée → livrée → terminée (+ en_litige) |
| Livraison (`apps/shipments`) | à planifier → prise en charge → en transit → arrivée → présentée → livrée (+ refusée / échec / retour expéditeur) |
| Reversement (`apps/shipments`) | non demandé → demandé → confirmé (+ bloqué litige) |
| Paiement (`apps/payments`, lot 8) | initiée → en attente → confirmée — fonds protégés |

## 7. Limites MVP assumées (documentées, pas cachées)

1. **Une livraison par commande.** Un panier peut théoriquement mélanger
   plusieurs boutiques ; au MVP, la livraison est portée par le vendeur
   qui expédie en premier et l'OTP vaut pour la commande entière. La
   découpe par boutique (sous-livraisons) fera l'objet d'un lot dédié.
2. **Livraison directe vendeur** (CDC §8 : parcours de preuve adapté).
   Le champ `nom_transporteur` est en place pour brancher un transporteur
   (événements + preuves photo) sans changer le modèle.
3. **Reversement simulé** (cf. §5) : branchement réel après accord
   prestataire.
4. **OTP affiché dans l'interface** au lieu d'un SMS : le prestataire SMS
   arrive en phase 2 — l'acheteur génère son code dans son espace
   authentifié (c'est déjà plus dur à voler qu'un SMS interceptable).

## 8. Mise en route

```bash
# backend
cd backend
python manage.py migrate          # applique shipments/0001_initial
python manage.py runserver        # :8000

# frontend
cd ../frontend
pnpm install
pnpm run build && pnpm start      # :3000

# QA (flux complet + attaques simulées)
bash scripts/qa_lot9.sh
```

Variables d'environnement (optionnelles, valeurs par défaut dans
`settings/base.py`) : `LIVRAISONS_FENETRE_HEURES` (48),
`LIVRAISONS_OTP_TENTATIVES` (5), `LIVRAISONS_OTP_VERROU_MINUTES` (15),
`LIVRAISONS_OTP_VALIDITE_HEURES` (24).

Comptes de démo : `demo_modou` (vendeur, boutique « Sëriñ Dakar ») et
`demo_fatou` (acheteuse), mot de passe `Demo1234!`.
