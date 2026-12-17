from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AsignacionViviendaViewSet,
    InfoAPIView,
    IntentoAccesoViewSet,
    PersonaViewSet,
    PuntoAccesoViewSet,
    TerrenoViewSet,
    ViviendaViewSet,
)

router = DefaultRouter()
router.register(r"personas", PersonaViewSet, basename="persona")
router.register(r"terrenos", TerrenoViewSet, basename="terreno")
router.register(r"viviendas", ViviendaViewSet, basename="vivienda")
router.register(r"accesos", PuntoAccesoViewSet, basename="acceso")
router.register(
    r"asignaciones-vivienda",
    AsignacionViviendaViewSet,
    basename="asignacion-vivienda",
)
router.register(
    r"intentos-acceso",
    IntentoAccesoViewSet,
    basename="intento-acceso",
)

urlpatterns = [
    path("info/", InfoAPIView.as_view(), name="api-info"),
    path("", include(router.urls)),
]