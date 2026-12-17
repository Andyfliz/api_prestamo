from rest_framework import serializers
from .models import (
    AsignacionVivienda,
    IntentoAcceso,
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


class IntentoAccesoSerializer(serializers.ModelSerializer):
    class Meta:
        model = IntentoAcceso
        fields = ["id", "persona", "acceso", "medio", "fecha", "resultado", "motivo"]
        read_only_fields = ["id", "persona", "fecha", "resultado", "motivo"]