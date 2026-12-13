# Permisos por rol

| Permiso | Admin | Capturista | Visualizador |
|---|:-:|:-:|:-:|
| Ver Dashboard | ✅ | ✅ | ✅ |
| Ver Registro, Administración y Estadísticas | ✅ | ✅ | ❌ |
| Crear y editar cirugías | ✅ | ✅ | ❌ |
| Cambiar estatus | ✅ | ✅ | ❌ |
| **Cancelar y reactivar cirugías** (con motivo) | ✅ | ✅ | ❌ |
| Eliminar cirugías | ❌ | ❌ | ❌ |
| Escribir y corregir la **nota postquirúrgica** (solo finalizadas) | ✅ | ✅ | ❌ |
| Cambiar cuánto tiempo se ven las **finalizadas** en el Dashboard | ✅ | ✅ | ❌ |
| Buscar en el historial | ✅ | ✅ | ❌ |
| Ver **Estadísticas** | ✅ | ✅ | ❌ |
| Descargar en PDF (individual, día, semana, mes) | ✅ | ✅ | ❌ |
| **Descargar en XLSX** (individual, día, semana, mes) | ✅ | ❌ | ❌ |
| **Descargar histórico completo (XLSX)** | ✅ | ❌ | ❌ |
| Gestionar usuarios | ✅ | ❌ | ❌ |
| Agregar, corregir y dar de baja **médicos y equipos** | ✅ | ❌ | ❌ |
| Ver y descargar la bitácora | ✅ | ❌ | ❌ |
| **Duración de la sesión** | 12 h | 24 h | 30 días |

## Notas

- **Ocultar no es bloquear:** que un botón no aparezca es solo comodidad. La protección real está en el servidor: una acción no permitida responde **403** (sin permiso) o **401** (sin sesión). Lo verifican `tests/test_auth.py` y `tests/test_usuarios.py`.
- **Cambios inmediatos:** si un admin cambia el rol de alguien o lo desactiva, aplica en su siguiente acción, aunque tenga una sesión abierta.
- **Ningún admin puede quitarse a sí mismo** el rol ni desactivar su propia cuenta: el sistema nunca se queda sin administrador.
- **Nadie elimina cirugías**, ni el admin: se cancelan con motivo. Las eliminaciones anteriores a este cambio siguen en la bitácora.
- **Médicos y equipos no se borran:** se dan de baja. Dejan de aparecer en el formulario, pero las cirugías que ya los tenían los conservan.
- **Bitácora:** todo movimiento queda registrado con el rol y el nombre de quien lo hizo en ese momento (por ejemplo `capturista:Andrea_Villanueva`); los cambios automáticos de estatus aparecen como `sistema`.
- Los permisos están definidos en `app/seguridad.py` (backend) y `static/js/state.js` (qué páginas se muestran).

## Funcionalidades agregadas

| Funcionalidad | Qué hace | Quién la usa |
|---|---|---|
| **Inicio de sesión** | Cada persona entra con su usuario y contraseña. Sin sesión no se ve nada. | Todos |
| **Roles** | Admin, Capturista y Visualizador, cada uno con lo que le corresponde (tabla de arriba). | Todos |
| **Gestión de usuarios** | Crear cuentas, cambiar nombre o rol, desactivar/activar y restablecer contraseñas. Página **Administrador**, pestaña Usuarios. | Admin |
| **Bitácora** | Registro de todo lo que se crea, edita, cambia de estatus, cancela o reactiva (cirugías, usuarios, médicos, equipos y ajustes), con quién y cuándo. Se puede filtrar por fechas y descargar en PDF o XLSX (todo el historial o un periodo). Página **Administrador**, pestaña Bitácora. | Admin |
| **Búsqueda en el historial** | Busca cirugías de cualquier fecha por nombre del paciente o del cirujano, sin importar mayúsculas ni acentos. Resultados por páginas. En **Administración**. | Admin, Capturista |
| **Histórico completo** | Botón **Histórico completo (XLSX)** que descarga todas las cirugías registradas. En **Administración**. | Admin |
| **Cancelar con motivo** | Las cirugías ya no se eliminan: se cancelan escribiendo el motivo (mínimo 8 caracteres). La cancelada libera el quirófano, sale del Dashboard y no cuenta en los totales, pero sigue en Registro, Administración y los reportes (columna **Motivo de cancelación**: en el XLSX siempre; en el PDF solo si hay alguna). Es de solo lectura hasta que se **reactiva**, y vuelve a *En espera*. | Admin, Capturista |
| **Reporte mensual** | Se elige cualquier mes y año y se descarga ese mes completo. En **Administración**. | Admin (PDF y XLSX), Capturista (PDF) |
| **XLSX solo para el admin** | Los demás roles descargan únicamente en PDF; el servidor rechaza (403) cualquier XLSX que no pida un admin. | Admin |
| **Datos clínicos** | Cada cirugía lleva edad y sexo (obligatorios), y diagnóstico y servicios especiales (opcionales). Se quitó el código de paciente. Aparecen en el formulario, el dashboard y los reportes. | Todos |
| **Versiones nuevas sin borrar caché** | Al publicar una nueva versión, las pantallas (incluida la TV) la cargan al recargar la página, sin tener que borrar la caché del navegador. | Todos |
| **Catálogo de médicos** | El cirujano se elige de una lista cerrada con los médicos activos (nombre y especialidad). Corregir el nombre de un médico lo corrige en sus cirugías. Las cirugías registradas antes del catálogo conservan su cirujano como texto. Página **Administrador**, pestaña Médicos. | Admin (administra), Capturista (elige) |
| **Equipos** | Catálogo de equipos y selección múltiple al registrar o editar una cirugía. Página **Administrador**, pestaña Equipos. | Admin (administra), Capturista (elige) |
| **Nota postquirúrgica** | Texto libre que aparece al editar una cirugía **finalizada**. Se puede corregir siempre y va en los reportes. | Admin, Capturista |
| **Finalizadas en el Dashboard** | Una cirugía finalizada sigue en el Dashboard el tiempo configurado (60 min por defecto), atenuada y solo si sobra lugar: primero van las en progreso y luego las en espera. El ajuste ⚙ del Dashboard aplica a todas las pantallas. | Admin, Capturista (ajustan); todos la ven |
| **Capturista y hora de captura** | Cada tarjeta del Dashboard muestra quién registró la cirugía. La hora de captura es la del servidor en el momento del clic en *Registrar*. | Todos |
| **Aseguradora o Particular** | El formulario pregunta el tipo de pago y sugiere las aseguradoras ya usadas. El Dashboard solo muestra *Aseguradora* o *Sin aseguradora*; la BD y los reportes guardan el nombre o *Particular*. | Todos |
| **Estadísticas** | Página con los datos de un año: totales, particulares y con aseguradora, cirugías por mes, top 5 de cirujanos, por aseguradora, por especialidad, uso de equipos y por estatus. | Admin, Capturista |
| **Reportes con más datos** | El XLSX trae fechas reales de Excel, filtros y columnas para estadística (día, mes, grupo de edad, especialidad, equipos, capturista, anticipación, nota…) y una hoja **Resumen** con conteos y porcentajes. El PDF agrega capturista, especialidad y un renglón con equipos y nota. | Admin (XLSX), Capturista (PDF) |
