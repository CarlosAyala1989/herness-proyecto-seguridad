"""Treinta y dos incidentes, agrupados por ocho escenarios y con causas reservadas."""

import json
from hashlib import sha256

from aplicacion.esquemas.estudios import CasoEstudio

_FILAS = (
    ("WEB-01", "servidor_web", "Servidor web detenido", "nginx detenido", "nginx_detenido"),
    (
        "WEB-02",
        "servidor_web",
        "Error de sintaxis web",
        "directiva nginx inválida",
        "nginx_sintaxis",
    ),
    ("WEB-03", "servidor_web", "Puerto HTTP ocupado", "proceso ajeno ocupa 8080", "puerto_ocupado"),
    (
        "WEB-04",
        "servidor_web",
        "Servidor escucha otro puerto",
        "listen HTTP incorrecto",
        "puerto_http",
    ),
    (
        "PRX-01",
        "proxy_backend",
        "Aplicación dependiente detenida",
        "backend detenido",
        "backend_detenido",
    ),
    (
        "PRX-02",
        "proxy_backend",
        "Proxy apunta a otro puerto",
        "upstream incorrecto",
        "puerto_upstream",
    ),
    (
        "PRX-03",
        "proxy_backend",
        "Nombre del upstream no resuelve",
        "hostname de upstream inválido",
        "dns_upstream",
    ),
    (
        "PRX-04",
        "proxy_backend",
        "Backend enlazado a otra dirección",
        "bind backend incorrecto",
        "bind_backend",
    ),
    (
        "ARC-01",
        "archivos_permisos",
        "Documento sin permiso de lectura",
        "modo del documento incorrecto",
        "permiso_documento",
    ),
    (
        "ARC-02",
        "archivos_permisos",
        "Directorio sin permiso de acceso",
        "falta permiso de ejecución del directorio",
        "permiso_directorio",
    ),
    (
        "ARC-03",
        "archivos_permisos",
        "Aplicación no puede escribir",
        "propietario del almacén incorrecto",
        "propietario_almacen",
    ),
    (
        "ARC-04",
        "archivos_permisos",
        "Acceso HTTP denegado",
        "regla de acceso bloquea peticiones",
        "acceso_denegado",
    ),
    (
        "ALM-01",
        "almacenamiento",
        "Espacio del almacén agotado",
        "registro crecido llena tmpfs acotado",
        "espacio_agotado",
    ),
    (
        "ALM-02",
        "almacenamiento",
        "Inodos del almacén agotados",
        "archivos temporales consumen inodos",
        "inodos_agotados",
    ),
    (
        "ALM-03",
        "almacenamiento",
        "Directorio de registros ausente",
        "ruta de log inexistente",
        "directorio_log",
    ),
    (
        "ALM-04",
        "almacenamiento",
        "Base de datos bloqueada",
        "transacción exclusiva persistente",
        "sqlite_bloqueada",
    ),
    ("TLS-01", "tls", "Certificado caducado", "certificado expirado", "tls_caducado"),
    (
        "TLS-02",
        "tls",
        "Clave no corresponde al certificado",
        "par certificado/clave incompatible",
        "tls_clave",
    ),
    ("TLS-03", "tls", "Certificado para otro dominio", "SAN incorrecto", "tls_dominio"),
    ("TLS-04", "tls", "HTTPS escucha otro puerto", "listen TLS incorrecto", "puerto_tls"),
    (
        "APP-01",
        "configuracion_aplicacion",
        "Configuración ilegible de la aplicación",
        "JSON malformado",
        "app_json",
    ),
    (
        "APP-02",
        "configuracion_aplicacion",
        "Modo requerido ausente",
        "falta modo de producción",
        "app_modo",
    ),
    (
        "APP-03",
        "configuracion_aplicacion",
        "Respuesta almacenada obsoleta",
        "caché con estado incorrecto",
        "cache_obsoleta",
    ),
    (
        "APP-04",
        "configuracion_aplicacion",
        "Latencia excesiva",
        "retardo configurado innecesario",
        "app_retardo",
    ),
    (
        "DES-01",
        "despliegue_contenido",
        "Versión web incorrecta",
        "documento de versión anterior",
        "contenido_obsoleto",
    ),
    (
        "DES-02",
        "despliegue_contenido",
        "Despliegue apunta a ruta ausente",
        "enlace current roto",
        "enlace_roto",
    ),
    (
        "DES-03",
        "despliegue_contenido",
        "Cabecera de versión incorrecta",
        "cabecera de despliegue desactualizada",
        "cabecera_version",
    ),
    (
        "DES-04",
        "despliegue_contenido",
        "Artefacto comprimido corrupto",
        "gzip inválido servido al cliente",
        "gzip_corrupto",
    ),
)


def listar_casos() -> tuple[CasoEstudio, ...]:
    casos = [
        CasoEstudio(
            id=id_caso,
            escenario=escenario,
            titulo=titulo,
            causa=causa,
            dificultad="simple" if id_caso in {"WEB-01", "PRX-01"} else "media",
            fallos=[fallo],
        )
        for id_caso, escenario, titulo, causa, fallo in _FILAS
    ]
    for indice, titulo, fallos in (
        (
            1,
            "Configuración web inválida y documento inaccesible",
            ["nginx_sintaxis", "permiso_documento"],
        ),
        (2, "Backend detenido y upstream incorrecto", ["backend_detenido", "puerto_upstream"]),
        (3, "Almacén lleno y caché obsoleta", ["espacio_agotado", "cache_obsoleta"]),
        (4, "TLS caducado y raíz web incorrecta", ["tls_caducado", "raiz_web"]),
    ):
        casos.append(
            CasoEstudio(
                id=f"MIX-{indice:02}",
                escenario="fallos_compuestos",
                titulo=titulo,
                causa=" + ".join(fallos),
                dificultad="compuesta",
                fallos=fallos,
            )
        )
    return tuple(casos)


def obtener_caso(identificador: str) -> CasoEstudio:
    for caso in listar_casos():
        if caso.id == identificador:
            return caso
    raise ValueError("El caso no pertenece al catálogo de 32 incidentes.")


def huella_catalogo() -> str:
    contenido = json.dumps(
        [c.model_dump() for c in listar_casos()], sort_keys=True, ensure_ascii=True
    )
    return sha256(contenido.encode()).hexdigest()
