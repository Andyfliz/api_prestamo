from rest_framework import serializers
from .models import (
    AsignacionVivienda,
    CredencialRFID,
    IntentoAcceso,
    InvitacionQR,
    Persona,
    PuntoAcceso,
    Terreno,
    Vivienda,
)


class PersonaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Persona
        fields = ["id", "usuario", "nombre", "documento", "activo"]


class TerrenoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Terreno
        fields = ["id", "nombre", "administrador", "duracion_invitacion_minutos"]


class ViviendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Vivienda
        fields = ["id", "terreno", "tipo", "codigo"]


class PuntoAccesoSerializer(serializers.ModelSerializer):
    class Meta:
        model = PuntoAcceso
        fields = ["id", "terreno", "nombre", "habilitado"]


class AsignacionViviendaSerializer(serializers.ModelSerializer):
    class Meta:
        model = AsignacionVivienda
        fields = ["id", "persona", "vivienda", "rol", "activo"]


class CredencialRFIDSerializer(serializers.ModelSerializer):
    class Meta:
        model = CredencialRFID
        fields = ["id", "persona", "uid", "estado"]


class InvitacionQRSerializer(serializers.ModelSerializer):
    duracion_minutos = serializers.SerializerMethodField()

    class Meta:
        model = InvitacionQR
        fields = [
            "id",
            "nombre_invitado",
            "acceso",
            "codigo_qr",
            "duracion_minutos",
            "emitida_en",
            "vence_en",
            "estado",
        ]
        read_only_fields = ["id", "codigo_qr", "emitida_en", "vence_en", "estado"]

    def get_duracion_minutos(self, obj):
        return obj.acceso.terreno.duracion_invitacion_minutos


class IntentoAccesoSerializer(serializers.ModelSerializer):
    class Meta:
        model = IntentoAcceso
        fields = ["id", "persona", "acceso", "medio", "fecha", "resultado", "motivo"]
        read_only_fields = ["id", "persona", "fecha", "resultado", "motivo"]