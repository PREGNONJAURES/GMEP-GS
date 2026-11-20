from django.db import models


# ==========================================
# EQUIPEMENTS
# ==========================================

class Equipement(models.Model):

    code = models.CharField(
        max_length=50,
        unique=True
    )

    designation = models.CharField(
        max_length=200
    )

    fabricant = models.CharField(
        max_length=150,
        blank=True
    )

    modele = models.CharField(
        max_length=150,
        blank=True
    )

    numero_serie = models.CharField(
        max_length=150,
        blank=True
    )

    date_acquisition = models.DateField(
        null=True,
        blank=True
    )

    valeur_acquisition = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    statut = models.CharField(
        max_length=50,
        default="Actif"
    )

    emplacement = models.CharField(
        max_length=255,
        blank=True
    )

    description = models.TextField(
        blank=True
    )

    def __str__(self):
        return self.designation


# ==========================================
# PIECES DETACHEES
# ==========================================

class PieceDetachee(models.Model):

    code = models.CharField(
        max_length=50,
        unique=True
    )

    designation = models.CharField(
        max_length=200
    )

    reference = models.CharField(
        max_length=200,
        blank=True
    )

    quantite_stock = models.IntegerField(
        default=0
    )

    stock_minimum = models.IntegerField(
        default=0
    )

    prix_unitaire = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    fournisseur = models.CharField(
        max_length=200,
        blank=True
    )

    def __str__(self):
        return self.designation


# ==========================================
# INTERVENTIONS
# ==========================================

class Intervention(models.Model):

    equipement = models.ForeignKey(
        Equipement,
        on_delete=models.CASCADE,
        related_name="interventions"
    )

    date_intervention = models.DateField()

    technicien = models.CharField(
        max_length=150
    )

    description = models.TextField()

    duree_heures = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=0
    )

    cout = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    def __str__(self):
        return f"{self.equipement} - {self.date_intervention}"


# ==========================================
# MAINTENANCE PREVENTIVE
# ==========================================

class MaintenancePreventive(models.Model):

    equipement = models.ForeignKey(
        Equipement,
        on_delete=models.CASCADE
    )

    libelle = models.CharField(
        max_length=200
    )

    frequence_jours = models.IntegerField()

    derniere_execution = models.DateField(
        null=True,
        blank=True
    )

    prochaine_execution = models.DateField(
        null=True,
        blank=True
    )

    actif = models.BooleanField(
        default=True
    )

    def __str__(self):
        return self.libelle


# ==========================================
# MAINTENANCE CORRECTIVE
# ==========================================

class MaintenanceCorrective(models.Model):

    equipement = models.ForeignKey(
        Equipement,
        on_delete=models.CASCADE
    )

    date_panne = models.DateField()

    description_panne = models.TextField()

    gravite = models.CharField(
        max_length=50,
        default="Moyenne"
    )

    statut = models.CharField(
        max_length=50,
        default="Ouverte"
    )

    date_resolution = models.DateField(
        null=True,
        blank=True
    )

    def __str__(self):
        return f"Panne {self.equipement}"


# ==========================================
# PLANNING MAINTENANCE
# ==========================================

class PlanningMaintenance(models.Model):

    equipement = models.ForeignKey(
        Equipement,
        on_delete=models.CASCADE
    )

    date_debut = models.DateField()

    date_fin = models.DateField()

    technicien = models.CharField(
        max_length=150
    )

    type_maintenance = models.CharField(
        max_length=100
    )

    commentaire = models.TextField(
        blank=True
    )

    def __str__(self):
        return f"{self.equipement} - {self.date_debut}"


# ==========================================
# HISTORIQUE MAINTENANCE
# ==========================================

class HistoriqueMaintenance(models.Model):

    equipement = models.ForeignKey(
        Equipement,
        on_delete=models.CASCADE
    )

    intervention = models.ForeignKey(
        Intervention,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    date_action = models.DateTimeField(
        auto_now_add=True
    )

    action = models.CharField(
        max_length=255
    )

    utilisateur = models.CharField(
        max_length=150
    )

    def __str__(self):
        return self.action


# ==========================================
# COUTS MAINTENANCE
# ==========================================

class CoutMaintenance(models.Model):

    equipement = models.ForeignKey(
        Equipement,
        on_delete=models.CASCADE
    )

    intervention = models.ForeignKey(
        Intervention,
        on_delete=models.CASCADE
    )

    cout_main_oeuvre = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    cout_pieces = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    cout_externe = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    cout_total = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        default=0
    )

    def save(self, *args, **kwargs):

        self.cout_total = (
            self.cout_main_oeuvre +
            self.cout_pieces +
            self.cout_externe
        )

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.equipement} - {self.cout_total}"