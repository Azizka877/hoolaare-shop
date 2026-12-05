# Lot 10 — Litiges protégés (CDC §5.3, §6, §7, §9, §11, §12, §16.1)

Le lot 10 complète le cycle transactionnel : **une réclamation ouverte
dans les délais bloque le reversement** (RG-05), le support tranche avec
une **décision motivée** (RG-10) et les fonds suivent la décision —
remboursement de l'acheteur **ou** reversement au vendeur — de façon
**idempotente et journalisée** (RG-06).

## Ce qui a été installé

### Backend — app `apps/disputes` remplie

| Fichier | Contenu |
| --- | --- |
| `models.py` | `Litige` (motifs CDC §5.3, statuts CDC §11, décision motivée, `tranche_par`), `PieceJointe` (empreinte SHA-256, validation), `EvenementLitige` (journal immuable), `Remboursement` + `EvenementRemboursement` (CDC §12 : Refund) |
| `services.py` | ouverture dans les délais, réponse vendeur, dépôt de preuves validé en profondeur, examen + tranchement (admin), retour reçu, consultations — tout sous `select_for_update`, idempotent |
| `serializers.py` | entrées blindées (`nettoyer_texte`, choix fermés), sorties complètes |
| `api/urls.py` + `api/views.py` | routes fines `/api/v1/disputes/…`, 404 générique hors parties, 403 hors rôle (RG-10) |
| `admin.py` | supervision lecture seule : journaux infalsifiables (RG-06) |
| `migrations/0001_initial.py` | schéma prêt à migrer |

Raccordements chirurgicaux :

- `apps/orders/models.py` : statut `RETOURNEE` ajouté (CDC §11) + migration `0002` ;
- `apps/shipments/services.py` : `demander_reversement_apres_litige()` — point d'entrée public utilisé par la décision admin en faveur du vendeur (réutilise tout le mécanisme RG-06 du lot 9) ;
- `config/settings/base.py` : throttle `litiges` (30/min) + réglages `LITIGES` ;
- `config/urls.py` : include `api/v1/disputes/`.

### Frontend

- `src/hooks/useLitige.ts` : état serveur TanStack Query (polling 10 s
  tant que le dossier vit) + mutations (ouvrir, répondre, déposer une
  preuve, confirmer le retour) ;
- `src/app/commandes/[reference]/page.tsx` : bande litige complète sur la
  page de suivi — dossier partagé acheteur/vendeur (chronologie, preuves,
  décision), formulaire d'ouverture avec motif fermé, réponse vendeur,
  dépôt photos/vidéos, bouton « colis reçu → remboursement » ;
- `src/components/vendeur/PanneauLitiges.tsx` : file des litiges côté
  espace vendeur, lien vers le dossier ;
- `src/types/index.ts`, `src/lib/api.ts` : types et client HTTP.

### QA

`scripts/qa_lot10.sh` — 14 sections (voir plus bas).

## Règles appliquées

- **RG-05** : le litige s'ouvre DANS LES DÉLAIS — fenêtre d'inspection
  active (commande livrée) ou motif « produit non reçu » tant que le
  colis voyage, ou livraison interrompue (refusée / échec / retour).
  Sinon 400. Dès l'ouverture : `Livraison.statut_reversement →
  BLOQUE_LITIGE`, et toute demande ultérieure du lot 9 re-vérifie
  `commande.statut == EN_LITIGE` avant de libérer des fonds.
- **RG-06** : idempotence partout — un litige par commande (OneToOne),
  empreintes uniques sur les événements et les pièces (même fichier
  deux fois = refus), remboursement confirmé une seule fois, rejeux
  ignorés sans double état. Chaque action est journalisée immuablement.
- **RG-08** : statut du litige DISTINCT des statuts commande / livraison /
  paiement / reversement ; synchronisés uniquement par transitions
  explicites sous verrou.
- **RG-10** : examen et tranchement réservés au rôle `admin` (ou staff) ;
  la décision porte `tranche_par` + `tranche_le` + événement DECISION ;
  les journaux Django admin sont en lecture seule intégrale.
- **CDC §9 (décision motivée)** : `trancher` exige au moins 20
  caractères de décision ; deux issues possibles :
  - `reversement_vendeur` : la commande quitte « en_litige », le
    reversement lot 9 est exécuté immédiatement, litige clos ;
  - `remboursement_acheteur` : commande → « Retournée », livraison →
    « retour_expediteur », `Remboursement` DEMANDÉ (montant = total
    commande relu en base, RG-01) ; le vendeur confirme la réception du
    retour (`retour-recu`) → remboursement CONFIRMÉ (simulation
    prestataire) → litige clos.
- **CDC §14 (validation stricte des fichiers)** : pièces limitées aux
  extensions JPG/PNG/WebP/MP4/WebM, tailles plafonnées (5/20 Mo),
  SIGNATURE BINAIRE vérifiée (magic bytes) et décodage réel des images
  via Pillow — un `.exe` renommé `.jpg` est refusé. Légendes et textes
  nettoyés (`nettoyer_texte`, anti-XSS stocké) ; le front React échappe
  tout rendu.
- **CDC §17 (délais visibles)** : le délai de réponse vendeur (48 h par
  défaut, réglable via `LITIGES_DELAI_REPONSE_HEURES`) est stocké sur le
  litige et affiché côté frontend.

## API v1 — `/api/v1/disputes/`

| Route | Acteur | Effet |
| --- | --- | --- |
| `POST commande/<ref>/ouvrir/` | ACHETEUR | ouvre le litige (RG-05), bloque le reversement |
| `GET commande/<ref>/` | parties + admin | dossier complet (statuts, preuves, décision) |
| `POST commande/<ref>/pieces/` | parties | dépose une preuve (multipart) |
| `POST commande/<ref>/repondre/` | VENDEUR | réponse → « en examen » |
| `POST commande/<ref>/retour-recu/` | VENDEUR | réception du retour → remboursement confirmé → clos |
| `POST commande/<ref>/examen/` | ADMIN | passage en examen (idempotent) |
| `POST commande/<ref>/trancher/` | ADMIN | décision motivée + effet financier (RG-06) |
| `GET mes-litiges/` | acheteur (admin : tous) | liste |
| `GET vendeur/` | VENDEUR | litiges de ses boutiques |
| `GET admin/` | ADMIN | centre de résolution (RG-10) |

## QA — `bash scripts/qa_lot10.sh` (14 sections)

1. Comptes de démo (idempotent : `demo_admin`, `demo_tiers`, stock).
2. JWT des quatre rôles.
3. Préparation de 3 commandes livrées via la chaîne lot 9.
4. Ouverture du litige A (motif + description) → commande `en_litige`.
5. Garde-fous : doublon, vendeur, tiers, motif hors liste → 400.
6. Réponse vendeur → en examen ; preuves : PNG OK (201), même fichier
   2 fois → 400, texte renommé `.png` → 400 (signature binaire), `.txt`
   → 400, 6 Mo → 400, tiers → 400.
7. Attaques de rôle examen/trancher/admin → 403 ; tiers → 404.
8. Examen admin idempotent.
9. Tranchement blindé : sans décision, décision courte, issue inconnue → 400.
10. Scénario CDC §16.1 : réclamation fondée → retour + remboursement
    REMB-… (montant = total, RG-01), retour reçu → confirmé → clos,
    idempotent.
11. Scénario CDC §16.1 bis : réclamation non fondée → reversement
    REV-… confirmé, commande terminée, litige clos, re-trancher → 400.
12. RG-05 : reversement « Bloqué — litige ouvert » dès l'ouverture, et
    encore après expiration de la fenêtre (`expirer_inspections`).
13. Anti-XSS stocké : `<script>` nettoyé à l'entrée.
14. Ouverture après fonds reversés → 400 ; les trois files.

## Limites MVP assumées

- `Remboursement` vit dans `apps/disputes` (déplacement vers
  `apps/payments` lors du branchement prestataire réel) ;
- prestataire en mode **simulation** (aucun transfert réel — même
  contrat que les lots 8 et 9, branchement PayDunya hors MVP) ;
- un seul litige par commande au MVP ; la réouverture après clôture
  passe par le support ;
- notifications email/SMS reportées (CDC §16 : « selon budget ») ;
- l'interface admin du centre de résolution reste l'API + Django admin
  au MVP (le front admin dédié est un lot ultérieur).
