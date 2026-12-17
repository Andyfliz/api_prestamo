import uuid
from django.conf import settings
from django.db import models
from django.utils import timezone


class Persona(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="persona",
    )
    nombre = models.CharField(max_length=150)
    documento = models.CharField(max_length=30, unique=True)
    activo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} ({self.documento})"


class Terreno(models.Model):
    nombre = models.CharField(max_length=120, unique=True)
    administrador = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        related_name="terrenos_administrados",
    )
    duracion_invitacion_minutos = models.PositiveIntegerField(default=30)

    def __str__(self):
        return self.nombre


class Vivienda(models.Model):
    TIPO_CHOICES = [
        ("CASA", "Casa"),
        ("DEPARTAMENTO", "Departamento"),
    ]
    terreno = models.ForeignKey(
        Terreno, on_delete=models.CASCADE, related_name="viviendas"
    )
    tipo = models.CharField(max_length=20, choices=TIPO_CHOICES)
    codigo = models.CharField(max_length=50)

    class Meta:
        unique_together = ("terreno", "codigo")

    def __str__(self):
        return f"{self.terreno.nombre} - {self.codigo}"


class AsignacionVivienda(models.Model):
    ROL_CHOICES = [
        ("PROPIETARIO_ADMIN", "Propietario administrador"),
        ("PROPIETARIO", "Propietario"),
        ("ARRENDATARIO", "Arrendatario"),
        ("CONVIVIENTE", "Conviviente"),
    ]
    persona = models.ForeignKey(
        Persona, on_delete=models.CASCADE, related_name="asignaciones_vivienda"
    )
    vivienda = models.ForeignKey(
        Vivienda, on_delete=models.CASCADE, related_name="asignaciones"
    )
    rol = models.CharField(max_length=25, choices=ROL_CHOICES)
    activo = models.BooleanField(default=True)

    class Meta:
        unique_together = ("persona", "vivienda")

    def __str__(self):
        return f"{self.persona.nombre} -> {self.vivienda.codigo} ({self.rol})"


class PuntoAcceso(models.Model):
    terreno = models.ForeignKey(
        Terreno, on_delete=models.CASCADE, related_name="puntos_acceso"
    )
    nombre = models.CharField(max_length=120)
    habilitado = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.nombre} ({self.terreno.nombre})"


class TrabajadorTerreno(models.Model):
    persona = models.ForeignKey(
        Persona, on_delete=models.CASCADE, related_name="trabajos_terreno"
    )
    terreno = models.ForeignKey(
        Terreno, on_delete=models.CASCADE, related_name="trabajadores"
    )
    cargo = models.CharField(max_length=100, default="Trabajador")
    activo = models.BooleanField(default=True)

    class Meta:
        unique_together = ("persona", "terreno")

    def __str__(self):
        return f"{self.persona.nombre} - {self.terreno.nombre} ({self.cargo})"


class AutorizacionAcceso(models.Model):
    persona = models.ForeignKey(
        Persona, on_delete=models.CASCADE, related_name="autorizaciones_acceso"
    )
    acceso = models.ForeignKey(
        PuntoAcceso, on_delete=models.CASCADE, related_name="autorizaciones"
    )
    activa = models.BooleanField(default=True)

    class Meta:
        unique_together = ("persona", "acceso")

    def __str__(self):
        return f"{self.persona.nombre} -> {self.acceso.nombre}"


class CredencialRFID(models.Model):
    ESTADO_CHOICES = [
        ("ACTIVA", "Activa"),
        ("BLOQUEADA", "Bloqueada"),
        ("INACTIVA", "Inactiva"),
    ]
    persona = models.ForeignKey(
        Persona, on_delete=models.CASCADE, related_name="credenciales_rfid"
    )
    uid = models.CharField(max_length=64, unique=True)
    estado = models.CharField(max_length=15, choices=ESTADO_CHOICES, default="ACTIVA")

    def __str__(self):
        return f"{self.uid} ({self.estado})"


class InvitacionQR(models.Model):
    ESTADO_CHOICES = [
        ("VIGENTE", "Vigente"),
        ("UTILIZADA", "Utilizada"),
        ("REVOCADA", "Revocada"),
        ("VENCIDA", "Vencida"),
    ]
    solicitante = models.ForeignKey(
        Persona, on_delete=models.CASCADE, related_name="invitaciones_creadas"
    )
    acceso = models.ForeignKey(
        PuntoAcceso, on_delete=models.CASCADE, related_name="invitaciones_qr"
    )
    nombre_invitado = models.CharField(max_length=150)
    codigo_qr = models.CharField(max_length=64, unique=True, default=uuid.uuid4)
    emitida_en = models.DateTimeField(auto_now_add=True)
    vence_en = models.DateTimeField()
    estado = models.CharField(max_length=15, choices=ESTADO_CHOICES, default="VIGENTE")
    usada_en = models.DateTimeField(null=True, blank=True)

    def actualizar_vencimiento_si_aplica(self):
        if self.estado == "VIGENTE" and timezone.now() >= self.vence_en:
            self.estado = "VENCIDA"
            self.save(update_fields=["estado"])

    def __str__(self):
        return f"QR {self.nombre_invitado} -> {self.acceso.nombre} ({self.estado})"


class IntentoAcceso(models.Model):
    MEDIO_CHOICES = [
        ("UID", "UID"),
        ("MOVIL", "Móvil"),
        ("QR", "QR"),
    ]
    RESULTADO_CHOICES = [
        ("PERMITIDO", "Permitido"),
        ("DENEGADO", "Denegado"),
    ]
    persona = models.ForeignKey(
        Persona,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="intentos_acceso",
    )
    acceso = models.ForeignKey(
        PuntoAcceso,
        on_delete=models.PROTECT,
        related_name="intentos",
    )
    invitacion = models.ForeignKey(
        InvitacionQR,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="intentos",
    )
    referencia_qr = models.CharField(max_length=40, blank=True)
    medio = models.CharField(max_length=10, choices=MEDIO_CHOICES, default="MOVIL")
    fecha = models.DateTimeField(auto_now_add=True)
    resultado = models.CharField(max_length=15, choices=RESULTADO_CHOICES)
    motivo = models.CharField(max_length=200)

    class Meta:
        ordering = ["-fecha", "-id"]

    def __str__(self):
        return f"{self.medio} | {self.acceso.nombre} | {self.resultado}"