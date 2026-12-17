from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from acceso.models import (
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


class Command(BaseCommand):
    help = "Carga datos idempotentes para SmartConnect (~100 por tabla maestra)"

    @transaction.atomic
    def handle(self, *args, **options):
        User = get_user_model()
        clave_demo = "SmartConnect123!"

        def asegurar_usuario(username, is_staff=False):
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={"is_staff": is_staff},
            )
            user.set_password(clave_demo)
            user.is_staff = is_staff
            user.save()
            return user

        admin_user = asegurar_usuario("admin_sc", is_staff=True)
        res_ok_user = asegurar_usuario("residente_ok")
        res_no_user = asegurar_usuario("residente_sin_permiso")
        trab_user = asegurar_usuario("trabajador_sin_vivienda")

        admin_persona, _ = Persona.objects.get_or_create(
            documento="10.000.000-1",
            defaults={
                "nombre": "Administrador Terreno Demo",
                "usuario": admin_user,
                "activo": True,
            },
        )
        if admin_persona.usuario_id != admin_user.id:
            admin_persona.usuario = admin_user
            admin_persona.save()

        terrenos = []
        for i in range(1, 101):
            terreno, _ = Terreno.objects.get_or_create(
                nombre=f"Terreno SmartConnect {i:03d}",
                defaults={
                    "administrador": admin_persona,
                    "duracion_invitacion_minutos": 30,
                },
            )
            terrenos.append(terreno)

        personas = []
        for i in range(1, 101):
            persona, _ = Persona.objects.get_or_create(
                documento=f"20.{i:03d}.{i:03d}-{i % 10}",
                defaults={"nombre": f"Persona Demo {i:03d}", "activo": True},
            )
            personas.append(persona)

        personas[0].usuario = res_ok_user
        personas[0].nombre = "Residente Autorizado Demo"
        personas[0].save()

        personas[1].usuario = res_no_user
        personas[1].nombre = "Residente Sin Permiso Demo"
        personas[1].save()

        personas[2].usuario = trab_user
        personas[2].nombre = "Trabajador Sin Vivienda Demo"
        personas[2].save()

        viviendas = []
        accesos = []
        for i in range(1, 101):
            terreno = terrenos[(i - 1) % len(terrenos)]
            vivienda, _ = Vivienda.objects.get_or_create(
                terreno=terreno,
                codigo=f"VIV-{i:03d}",
                defaults={"tipo": "CASA" if i % 2 == 0 else "DEPARTAMENTO"},
            )
            viviendas.append(vivienda)

            acceso, _ = PuntoAcceso.objects.get_or_create(
                terreno=terreno,
                nombre=f"Acceso {i:03d} - {'Portón' if i % 2 == 0 else 'Peatonal'}",
                defaults={"habilitado": True},
            )
            accesos.append(acceso)

            estado_rfid = "BLOQUEADA" if i == 4 else "ACTIVA"
            CredencialRFID.objects.get_or_create(
                uid=f"UID-SC-{i:04d}",
                defaults={
                    "persona": personas[(i - 1) % len(personas)],
                    "estado": estado_rfid,
                },
            )

        AsignacionVivienda.objects.get_or_create(
            persona=personas[0],
            vivienda=viviendas[0],
            defaults={"rol": "PROPIETARIO_ADMIN", "activo": True},
        )
        AutorizacionAcceso.objects.get_or_create(
            persona=personas[0],
            acceso=accesos[0],
            defaults={"activa": True},
        )

        TrabajadorTerreno.objects.get_or_create(
            persona=personas[2],
            terreno=terrenos[0],
            defaults={"cargo": "Mantención", "activo": True},
        )
        AutorizacionAcceso.objects.get_or_create(
            persona=personas[2],
            acceso=accesos[0],
            defaults={"activa": True},
        )

        InvitacionQR.objects.get_or_create(
            codigo_qr="QR-DEMO-CAMILA-001",
            defaults={
                "solicitante": personas[0],
                "acceso": accesos[0],
                "nombre_invitado": "Camila Soto",
                "vence_en": timezone.now() + timedelta(minutes=30),
                "estado": "VIGENTE",
            },
        )

        if IntentoAcceso.objects.count() < 15:
            for j in range(1, 16):
                IntentoAcceso.objects.get_or_create(
                    motivo=f"Semilla historial #{j:02d}",
                    defaults={
                        "persona": personas[0] if j % 2 == 0 else personas[1],
                        "acceso": accesos[0] if j % 2 == 0 else accesos[1],
                        "medio": "MOVIL",
                        "resultado": "PERMITIDO" if j % 2 == 0 else "DENEGADO",
                    },
                )

        self.stdout.write(
            self.style.SUCCESS("Semillas SmartConnect cargadas sin duplicados.")
        )