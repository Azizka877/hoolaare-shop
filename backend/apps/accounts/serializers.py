import re
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from .services import creer_utilisateur, revoquer_sessions
from .models import Adresse, User



class InscriptionSerializer(serializers.Serializer):
    """Inscription acheteur/vendeur (CDC §8 : téléphone/email + mot de passe)."""

    username = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")
    role = serializers.ChoiceField(
        choices=[("acheteur", "Acheteur"), ("vendeur", "Vendeur")],
        default="acheteur",
    )
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Ce nom d'utilisateur est déjà pris.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        return creer_utilisateur(**validated_data)


class UtilisateurSerializer(serializers.ModelSerializer):
    # Feuille de route 3.3 : le front propose « définir un mot de passe »
    # aux comptes créés par l'achat sans compte (OTP) — la réponse du
    # /auth/me/ porte donc l'information (False = compte sans mot de passe).
    a_mot_de_passe = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "role",
            "is_phone_verified",
            "date_joined",
            "a_mot_de_passe",
        )
        read_only_fields = fields

    def get_a_mot_de_passe(self, obj):
        return bool(obj.has_usable_password())


class MonProfilSerializer(serializers.ModelSerializer):
    """PATCH /api/v1/auth/me/ — champs du profil modifiables par l'utilisateur (CDC §6).

    Modifiables : prénom, nom, email, téléphone.
    Non modifiables ici (lecture seule) : username, rôle, statut de vérification.
    Le changement de téléphone déclenchera une re-vérification OTP dans un lot ultérieur.
    """

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "phone")

    def validate_email(self, value):
        return (value or "").strip().lower()

    # --- Lot 34 : numéro modifié => téléphone redevient « non vérifié » ------
    def update(self, instance, validated_data):
        nouveau_numero = validated_data.get("phone")
        if nouveau_numero is not None and nouveau_numero != instance.phone:
            instance.is_phone_verified = False
            instance.otp_code = ""
            instance.otp_expires_at = None
        return super().update(instance, validated_data)

    def validate_phone(self, value):
        valeur = (value or "").strip()
        if valeur:
            autorises = set("+0123456789 ().-")
            if not (set(valeur) <= autorises and any(c.isdigit() for c in valeur)
                    and 6 <= len(valeur) <= 20):
                raise serializers.ValidationError(
                    "Numéro de téléphone invalide (ex. : +221 77 123 45 67)."
                )
        return valeur


# --- Lot 31 : adresses + sécurité du compte (CDC §6) -------------------------

class AdresseSerializer(serializers.ModelSerializer):
    """Adresse de livraison — l'exclusivité de l'adresse principale est gérée ici."""

    class Meta:
        model = Adresse
        fields = (
            "id", "libelle", "destinataire", "telephone",
            "ville", "quartier", "principale", "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_libelle(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("Le libellé est obligatoire.")
        return value.strip()[:60]

    def validate_destinataire(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("Le destinataire est obligatoire.")
        return value.strip()[:80]

    def validate_telephone(self, value):
        chiffres = re.sub(r"\D", "", value or "")
        if len(chiffres) < 8 or len(chiffres) > 20:
            raise serializers.ValidationError(
                "Le numéro doit contenir entre 8 et 20 chiffres."
            )
        return (value or "").strip()

    def validate_ville(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("La ville est obligatoire.")
        return value.strip()[:60]

    def validate_quartier(self, value):
        if not (value or "").strip():
            raise serializers.ValidationError("Le quartier / la rue est obligatoire.")
        return value.strip()[:160]

    def create(self, validated_data):
        user = self.context["request"].user
        if validated_data.get("principale"):
            Adresse.objects.filter(utilisateur=user).update(principale=False)
        elif not Adresse.objects.filter(utilisateur=user).exists():
            validated_data["principale"] = True  # première adresse = principale
        return Adresse.objects.create(utilisateur=user, **validated_data)

    def update(self, instance, validated_data):
        if validated_data.get("principale"):
            Adresse.objects.filter(utilisateur=instance.utilisateur).exclude(
                pk=instance.pk
            ).update(principale=False)
        return super().update(instance, validated_data)


class ChangementMotDePasseSerializer(serializers.Serializer):
    """Changement de mot de passe : ancien + nouveau + confirmation (CDC §6)."""

    ancien = serializers.CharField(write_only=True)
    nouveau = serializers.CharField(write_only=True, min_length=8)
    confirmation = serializers.CharField(write_only=True)

    def validate_ancien(self, value):
        if not self.instance.check_password(value or ""):
            raise serializers.ValidationError("Mot de passe actuel incorrect.")
        return value

    def validate_nouveau(self, value):
        validate_password(value, user=self.instance)
        return value

    def validate(self, attrs):
        if attrs.get("nouveau") != attrs.get("confirmation"):
            raise serializers.ValidationError(
                {"confirmation": "Les deux mots de passe ne correspondent pas."}
            )
        return attrs

    def save(self, **kwargs):
        self.instance.set_password(self.validated_data["nouveau"])
        self.instance.save(update_fields=["password"])
        # SEC-006 (audit 2026-12) : un changement de mot de passe révoque
        # TOUTES les sessions actives — un token volé ne survit pas à la
        # reprise du compte par son propriétaire.
        revoquer_sessions(self.instance)
        return self.instance


# --- Lot 34 : demande de vérification vendeur (CDC §14) ----------------------

TYPES_PIECE = ("CNI", "Passeport", "Registre de commerce", "Autre")


class DemandeVerificationSerializer(serializers.Serializer):
    """Dépôt de la demande de vérification vendeur (multipart/form-data)."""

    id_type = serializers.ChoiceField(choices=[(t, t) for t in TYPES_PIECE])
    id_document = serializers.FileField()

    def validate_id_document(self, value):
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Pièce trop volumineuse (max 5 Mo).")
        if value.size == 0:
            raise serializers.ValidationError("Fichier vide.")
        return value
