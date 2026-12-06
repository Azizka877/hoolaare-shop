"""L'app notifications n'expose pas de vues HTML — tout vit dans api/.

Routes (montées dans config/urls.py sous /api/v1/notifications/) :
  GET   /notifications/               — les 50 dernières du compte ;
  PATCH /notifications/<id>/          — marquer lue {"lu": true} ;
  POST  /notifications/tout_marquer_lu/ — tout marquer lu.
"""
