from datetime import timedelta
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import (
    AsignacionVivienda,
    AutorizacionAcceso,
    CredencialRFID,
    IntentoAcceso,
    InvitacionQR,
    Persona,
    PuntoAcceso,
    Terreno,
    TrabajadorTerreno,
    Vivienda,
)
from .serializers import (
    AsignacionViviendaSerializer,
    CredencialRFIDSerializer,
    IntentoAccesoSerializer,
    InvitacionQRSerializer,
    PersonaSerializer,
    PuntoAccesoSerializer,
    TerrenoSerializer,
    ViviendaSerializer,
)


def _es_admin_terreno(persona, terreno):
    return bool(persona and persona.activo and terreno.administrador_id == persona.id)


def _puede_gestionar_terreno(persona, terreno):
    if not persona or not persona.activo:
        return False
    if terreno.administrador_id == persona.id:
        return True
    return AsignacionVivienda.objects.filter(
        persona=persona,
        vivienda__terreno=terreno,
        rol="PROPIETARIO_ADMIN",
        activo=True,
    ).exists()


def _tiene_autorizacion_acceso(persona, acceso):
    if not persona or not persona.activo or not acceso.habilitado:
        return False
    if acceso.terreno.administrador_id == persona.id:
        return True
    if AutorizacionAcceso.objects.filter(persona=persona, acceso=acceso, activa=True).exists():
        return True
    es_trabajador_activo = TrabajadorTerreno.objects.filter(
        persona=persona, terreno=acceso.terreno, activo=True
    ).exists()
    tiene_vivienda_activa = AsignacionVivienda.objects.filter(
        persona=persona, vivienda__terreno=acceso.terreno, activo=True
    ).exists()
    return es_trabajador_activo or tiene_vivienda_activa


def _mascara_codigo_qr(codigo):
    if not codigo:
        return ""
    return f"QR-***{codigo[-4:]}" if len(codigo) > 4 else "QR-***"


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

    def partial_update(self, request, *args, **kwargs):
        terreno = self.get_object()
        persona = getattr(request.user, "persona", None)
        if not _es_admin_terreno(persona, terreno):
            return Response(
                {"detail": "Solo el administrador del terreno puede modificar su configuración."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().partial_update(request, *args, **kwargs)


class ViviendaViewSet(viewsets.ModelViewSet):
    queryset = Vivienda.objects.all().order_by("id")
    serializer_class = ViviendaSerializer
    permission_classes = [IsAuthenticated]


class PuntoAccesoViewSet(viewsets.ModelViewSet):
    queryset = PuntoAcceso.objects.all().order_by("id")
    serializer_class = PuntoAccesoSerializer
    permission_classes = [IsAuthenticated]


class CredencialRFIDViewSet(viewsets.ModelViewSet):
    queryset = CredencialRFID.objects.select_related("persona").order_by("id")
    serializer_class = CredencialRFIDSerializer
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

        if not _puede_gestionar_terreno(solicitante, vivienda.terreno):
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


class InvitacionQRViewSet(viewsets.ModelViewSet):
    queryset = InvitacionQR.objects.select_related("solicitante", "acceso__terreno").order_by("-id")
    serializer_class = InvitacionQRSerializer
    permission_classes = [IsAuthenticated]

    def create(self, request, *args, **kwargs):
        solicitante = getattr(request.user, "persona", None)
        nombre_invitado = request.data.get("nombre_invitado")
        acceso_id = request.data.get("acceso")

        if not nombre_invitado or not acceso_id:
            return Response(
                {"detail": "Debes enviar nombre_invitado y acceso."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        acceso = PuntoAcceso.objects.select_related("terreno").filter(id=acceso_id).first()
        if not acceso:
            return Response(
                {"detail": "El punto de acceso no existe."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if not _puede_gestionar_terreno(solicitante, acceso.terreno):
            return Response(
                {"detail": "No tienes permiso para emitir invitaciones en este acceso."},
                status=status.HTTP_403_FORBIDDEN,
            )

        duracion = acceso.terreno.duracion_invitacion_minutos or 30
        vence_en = timezone.now() + timedelta(minutes=duracion)

        invitacion = InvitacionQR.objects.create(
            solicitante=solicitante,
            acceso=acceso,
            nombre_invitado=nombre_invitado,
            vence_en=vence_en,
            estado="VIGENTE",
        )
        return Response(self.get_serializer(invitacion).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="revocar")
    def revocar(self, request, pk=None):
        invitacion = self.get_object()
        solicitante = getattr(request.user, "persona", None)
        if not _puede_gestionar_terreno(solicitante, invitacion.acceso.terreno):
            return Response(
                {"detail": "No tienes permiso para revocar esta invitación."},
                status=status.HTTP_403_FORBIDDEN,
            )
        invitacion.estado = "REVOCADA"
        invitacion.save(update_fields=["estado"])
        return Response({"id": invitacion.id, "estado": invitacion.estado}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="vigencia", permission_classes=[AllowAny])
    def vigencia(self, request):
        codigo = request.query_params.get("codigo", "").strip()
        if not codigo:
            return Response({"vigente": False, "motivo": "Código no informado."}, status=status.HTTP_400_BAD_REQUEST)

        invitacion = InvitacionQR.objects.filter(codigo_qr=codigo).first()
        if not invitacion:
            return Response({"vigente": False, "estado": "DESCONOCIDA"}, status=status.HTTP_200_OK)

        invitacion.actualizar_vencimiento_si_aplica()
        return Response(
            {
                "vigente": invitacion.estado == "VIGENTE",
                "estado": invitacion.estado,
                "vence_en": invitacion.vence_en,
            },
            status=status.HTTP_200_OK,
        )


class IntentoAccesoViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    serializer_class = IntentoAccesoSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        persona = getattr(self.request.user, "persona", None)
        if not persona:
            return IntentoAcceso.objects.none()

        qs = IntentoAcceso.objects.select_related("persona", "acceso__terreno", "invitacion")
        terrenos_admin_ids = list(persona.terrenos_administrados.values_list("id", flat=True))

        if terrenos_admin_ids:
            qs = qs.filter(acceso__terreno_id__in=terrenos_admin_ids)
        else:
            qs = qs.filter(persona=persona)

        terreno_id = self.request.query_params.get("terreno")
        persona_id = self.request.query_params.get("persona")
        acceso_id = self.request.query_params.get("acceso")
        resultado = self.request.query_params.get("resultado")
        fecha_desde = self.request.query_params.get("fecha_desde")
        fecha_hasta = self.request.query_params.get("fecha_hasta")

        if terreno_id:
            qs = qs.filter(acceso__terreno_id=terreno_id)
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
        medio = str(request.data.get("medio", "MOVIL")).upper()

        if not acceso_id:
            return Response(
                {"detail": "El campo 'acceso' es obligatorio."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if medio not in {"UID", "MOVIL", "QR"}:
            return Response(
                {"detail": "El campo 'medio' debe ser UID, MOVIL o QR."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        acceso = PuntoAcceso.objects.select_related("terreno").filter(id=acceso_id).first()
        if not acceso:
            return Response(
                {"detail": "El punto de acceso solicitado no existe."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if medio == "UID":
            uid = str(request.data.get("uid", "")).strip()
            cred = CredencialRFID.objects.select_related("persona").filter(uid=uid).first()
            if not cred:
                intento = IntentoAcceso.objects.create(
                    persona=None,
                    acceso=acceso,
                    medio="UID",
                    resultado="DENEGADO",
                    motivo="Credencial UID desconocida",
                )
                return Response(
                    {"id": intento.id, "resultado": intento.resultado, "motivo": intento.motivo},
                    status=status.HTTP_201_CREATED,
                )

            if cred.estado != "ACTIVA":
                intento = IntentoAcceso.objects.create(
                    persona=cred.persona,
                    acceso=acceso,
                    medio="UID",
                    resultado="DENEGADO",
                    motivo=f"Credencial en estado {cred.estado}",
                )
                return Response(
                    {"id": intento.id, "resultado": intento.resultado, "motivo": intento.motivo},
                    status=status.HTTP_201_CREATED,
                )

            autorizado = _tiene_autorizacion_acceso(cred.persona, acceso)
            intento = IntentoAcceso.objects.create(
                persona=cred.persona,
                acceso=acceso,
                medio="UID",
                resultado="PERMITIDO" if autorizado else "DENEGADO",
                motivo="UID autorizado" if autorizado else "Titular sin permiso para este acceso",
            )
            return Response(self.get_serializer(intento).data, status=status.HTTP_201_CREATED)

        if medio == "QR":
            codigo = str(request.data.get("codigo_qr", "")).strip()
            invitacion = InvitacionQR.objects.select_related("acceso", "solicitante").filter(codigo_qr=codigo).first()
            if not invitacion:
                intento = IntentoAcceso.objects.create(
                    persona=None,
                    acceso=acceso,
                    referencia_qr=_mascara_codigo_qr(codigo),
                    medio="QR",
                    resultado="DENEGADO",
                    motivo="Código QR desconocido",
                )
                return Response(
                    {"resultado": intento.resultado, "motivo": intento.motivo},
                    status=status.HTTP_201_CREATED,
                )

            invitacion.actualizar_vencimiento_si_aplica()
            if invitacion.estado != "VIGENTE":
                intento = IntentoAcceso.objects.create(
                    persona=None,
                    acceso=acceso,
                    invitacion=invitacion,
                    referencia_qr=_mascara_codigo_qr(codigo),
                    medio="QR",
                    resultado="DENEGADO",
                    motivo=f"Invitación QR en estado {invitacion.estado}",
                )
                return Response(
                    {"resultado": intento.resultado, "motivo": intento.motivo},
                    status=status.HTTP_201_CREATED,
                )

            if invitacion.acceso_id != acceso.id or not acceso.habilitado:
                intento = IntentoAcceso.objects.create(
                    persona=None,
                    acceso=acceso,
                    invitacion=invitacion,
                    referencia_qr=_mascara_codigo_qr(codigo),
                    medio="QR",
                    resultado="DENEGADO",
                    motivo="Invitación QR no válida para este punto de acceso",
                )
                return Response(
                    {"resultado": intento.resultado, "motivo": intento.motivo},
                    status=status.HTTP_201_CREATED,
                )

            invitacion.estado = "UTILIZADA"
            invitacion.usada_en = timezone.now()
            invitacion.save(update_fields=["estado", "usada_en"])

            intento = IntentoAcceso.objects.create(
                persona=None,
                acceso=acceso,
                invitacion=invitacion,
                referencia_qr=_mascara_codigo_qr(codigo),
                medio="QR",
                resultado="PERMITIDO",
                motivo="Invitación QR válida y canjeada",
            )
            return Response(
                {
                    "id": intento.id,
                    "resultado": intento.resultado,
                    "motivo": intento.motivo,
                    "nombre_invitado": invitacion.nombre_invitado,
                    "acceso": acceso.id,
                    "fecha": intento.fecha,
                },
                status=status.HTTP_201_CREATED,
            )

        # medio == "MOVIL"
        persona = getattr(request.user, "persona", None)
        if not persona or not persona.activo:
            return Response(
                {"detail": "La cuenta autenticada no tiene una persona activa asociada."},
                status=status.HTTP_403_FORBIDDEN,
            )

        autorizado = _tiene_autorizacion_acceso(persona, acceso)
        intento = IntentoAcceso.objects.create(
            persona=persona,
            acceso=acceso,
            medio="MOVIL",
            resultado="PERMITIDO" if autorizado else "DENEGADO",
            motivo="Acceso móvil autorizado" if autorizado else "Sin permiso para este acceso",
        )
        return Response(self.get_serializer(intento).data, status=status.HTTP_201_CREATED)