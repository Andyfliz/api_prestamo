from django.utils.dateparse import parse_datetime
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AsignacionVivienda,
    AutorizacionAcceso,
    IntentoAcceso,
    Persona,
    PuntoAcceso,
    Terreno,
    Vivienda,
)
from .serializers import (
    AsignacionViviendaSerializer,
    IntentoAccesoSerializer,
    PersonaSerializer,
    PuntoAccesoSerializer,
    TerrenoSerializer,
    ViviendaSerializer,
)


class InfoAPIView(APIView):
    permission_classes = [AllowAny]
    pagination_class = None

    def get(self, request):
        return Response(
            {
                "autor": ["Andy"],
                "asignatura": "Programación Back End",
                "proyecto": "SmartConnect",
                "descripcion": "API RESTful para control de acceso a terrenos y viviendas",
                "version": "1.0",
            },
            status=status.HTTP_200_OK,
        )


class PersonaViewSet(viewsets.ModelViewSet):
    queryset = Persona.objects.all().order_by("id")
    serializer_class = PersonaSerializer
    permission_classes = [IsAuthenticated]


class TerrenoViewSet(viewsets.ModelViewSet):
    queryset = Terreno.objects.all().order_by("id")
    serializer_class = TerrenoSerializer
    permission_classes = [IsAuthenticated]


class ViviendaViewSet(viewsets.ModelViewSet):
    queryset = Vivienda.objects.all().order_by("id")
    serializer_class = ViviendaSerializer
    permission_classes = [IsAuthenticated]


class PuntoAccesoViewSet(viewsets.ModelViewSet):
    queryset = PuntoAcceso.objects.all().order_by("id")
    serializer_class = PuntoAccesoSerializer
    permission_classes = [IsAuthenticated]


class AsignacionViviendaViewSet(viewsets.ModelViewSet):
    queryset = AsignacionVivienda.objects.select_related("persona", "vivienda__terreno").order_by("id")
    serializer_class = AsignacionViviendaSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        solicitante = getattr(request.user, "persona", None)
        persona_id = request.data.get("persona")
        vivienda_id = request.data.get("vivienda")
        rol = request.data.get("rol")

        if not persona_id or not vivienda_id or not rol:
            return Response(
                {"detail": "Debes enviar persona, vivienda y rol."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        vivienda = Vivienda.objects.select_related("terreno").filter(id=vivienda_id).first()
        if not vivienda:
            return Response(
                {"detail": "La vivienda indicada no existe."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not solicitante:
            return Response(
                {"detail": "Usuario sin persona asociada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        es_admin_terreno = vivienda.terreno.administrador_id == solicitante.id
        es_prop_admin = AsignacionVivienda.objects.filter(
            persona=solicitante,
            vivienda=vivienda,
            rol="PROPIETARIO_ADMIN",
            activo=True,
        ).exists()

        if not (es_admin_terreno or es_prop_admin):
            return Response(
                {"detail": "No tienes autoridad para asignar personas en esta vivienda."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if AsignacionVivienda.objects.filter(persona_id=persona_id, vivienda=vivienda).exists():
            return Response(
                {"detail": "La persona ya está asignada a esta vivienda."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = self.get_serializer(
            data={"persona": persona_id, "vivienda": vivienda.id, "rol": rol, "activo": True}
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class IntentoAccesoViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = IntentoAccesoSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        persona = getattr(self.request.user, "persona", None)
        if not persona:
            return IntentoAcceso.objects.none()

        qs = IntentoAcceso.objects.select_related("persona", "acceso__terreno")
        terrenos_admin_ids = persona.terrenos_administrados.values_list("id", flat=True)

        if terrenos_admin_ids:
            qs = qs.filter(acceso__terreno_id__in=terrenos_admin_ids)
        else:
            qs = qs.filter(persona=persona)

        persona_id = self.request.query_params.get("persona")
        acceso_id = self.request.query_params.get("acceso")
        resultado = self.request.query_params.get("resultado")
        fecha_desde = self.request.query_params.get("fecha_desde")
        fecha_hasta = self.request.query_params.get("fecha_hasta")

        if persona_id:
            qs = qs.filter(persona_id=persona_id)
        if acceso_id:
            qs = qs.filter(acceso_id=acceso_id)
        if resultado:
            qs = qs.filter(resultado=resultado.upper())
        if fecha_desde:
            dt_desde = parse_datetime(fecha_desde)
            if dt_desde:
                qs = qs.filter(fecha__gte=dt_desde)
        if fecha_hasta:
            dt_hasta = parse_datetime(fecha_hasta)
            if dt_hasta:
                qs = qs.filter(fecha__lte=dt_hasta)

        return qs.order_by("-fecha", "-id")

    def create(self, request, *args, **kwargs):
        acceso_id = request.data.get("acceso")
        medio = request.data.get("medio", "MOVIL")

        if not acceso_id:
            return Response(
                {"detail": "El campo 'acceso' es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        acceso = PuntoAcceso.objects.select_related("terreno").filter(id=acceso_id).first()
        if not acceso:
            return Response(
                {"detail": "El punto de acceso solicitado no existe."},
                status=status.HTTP_404_NOT_FOUND,
            )

        persona = getattr(request.user, "persona", None)
        if not persona or not persona.activo:
            return Response(
                {"detail": "La cuenta autenticada no tiene una persona activa asociada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if not acceso.habilitado:
            resultado = "DENEGADO"
            motivo = "Punto de acceso deshabilitado"
        else:
            tiene_auth = AutorizacionAcceso.objects.filter(
                persona=persona, acceso=acceso, activa=True
            ).exists()
            es_admin = acceso.terreno.administrador_id == persona.id
            if tiene_auth or es_admin:
                resultado = "PERMITIDO"
                motivo = "Autorización vigente para el acceso"
            else:
                resultado = "DENEGADO"
                motivo = "Sin autorización vigente para este acceso"

        intento = IntentoAcceso.objects.create(
            persona=persona,
            acceso=acceso,
            medio=medio,
            resultado=resultado,
            motivo=motivo,
        )
        return Response(self.get_serializer(intento).data, status=status.HTTP_201_CREATED)