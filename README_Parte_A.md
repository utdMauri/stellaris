# STELLARIS — Parte A | Motor astronómico

**Objetivo:** calcular la posición topocéntrica de una dirección celeste fija y aplicar las restricciones del reto 11 de CoAfina. Este módulo no consulta Gaia, VizieR ni otros servicios al ejecutarse. Es una simulación formativa; no controla telescopios físicos.

## 1. Archivos entregados

| Archivo | Uso |
|---|---|
| `astro.py` | Conversión local → UTC, motor de coordenadas, validación y geometría esférica de referencia |
| `demo_astro.py` | Cuatro casos reproducibles con el centro aproximado de las Pléyades (M45) |
| `tests/test_astro.py` | 39 pruebas automatizadas |
| `docs/casos_motor_A.csv` | Resultados calculados de la demostración, no observaciones instrumentales |
| `README_Parte_A.md` | Instrucciones de ejecución y de integración |

## 2. Preparar Windows y Visual Studio Code

Si el equipo ya clonó el repositorio, abrir **esa carpeta** en VS Code (File → Open Folder). En Terminal → New Terminal, seleccionar PowerShell. Desde la raíz del proyecto:

~~~powershell
Get-Location
Get-ChildItem
py -3.11 --version
~~~

Si aún no se creó el repositorio, trabajar temporalmente en una carpeta propia. Si no hay Python 3.11, instalarlo desde el sitio oficial y abrir una nueva terminal. Cuando el repositorio esté listo, copiar solamente los archivos del módulo A.

Si se trabaja en Git y la rama todavía no existe:

~~~powershell
git status
git switch main
git pull
git switch -c feature/astro
~~~

Si existe, usar `git switch feature/astro`. No cambiar de rama con cambios pendientes sin guardarlos primero.

## 3. Entorno virtual y dependencias

Crear `.venv` si todavía no existe:

~~~powershell
py -3.11 -m venv .venv
~~~

No es necesario activar PowerShell. Usar el ejecutable del entorno virtual:

~~~powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install "astropy>=6,<8" pytest tzdata
.\.venv\Scripts\python.exe -m pip install --upgrade astropy-iers-data
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "import astropy,pytest; print(astropy.__version__)"
~~~

Si el equipo ya tiene un requirements.txt definitivo, instalarlo y no sustituirlo desde esta rama. Coordinar las versiones con el integrante E. `tzdata` permite usar zonas IANA también en Windows. `astropy-iers-data` contiene tablas de orientación terrestre. Mantener este paquete reciente.

## 4. Copiar los archivos

Descomprimir el ZIP en una carpeta temporal y copiar `astro.py`, `demo_astro.py`, `tests/test_astro.py`, `docs/casos_motor_A.csv` y este README a la raíz del proyecto respetando las carpetas. No reemplazar archivos de otro integrante; si existen archivos del mismo nombre, revisar su contenido y coordinar la actualización.

Estructura mínima:

~~~
stellaris/
  .venv/
  astro.py
  demo_astro.py
  tests/
    test_astro.py
  docs/
    casos_motor_A.csv
  README_Parte_A.md
~~~

Dentro de VS Code, Ctrl+Shift+P → Python: Select Interpreter → elegir `.venv\Scripts\python.exe`.

## 5. Ejecutar y comprobar

~~~powershell
.\.venv\Scripts\python.exe demo_astro.py
.\.venv\Scripts\python.exe -m pytest tests/test_astro.py -q
~~~

La demostración utiliza latitud aproximada -1.67°, longitud -78.65° y altura 2750 m en Riobamba, un objetivo ICRS con RA=56.75° y Dec=24.12°, zona America/Guayaquil. El límite horario máximo es ±4 h; la altitud máxima, 85°.

| Fecha y hora local | Altitud mínima | Altitud calculada | Azimut | H | Estado |
|---|---:|---:|---:|---:|---|
| 27/11/2026 21:00 | 10° | 44.300° | 53.017° | -2.5877 h | Permitido |
| 27/11/2026 14:00 | 10° | -48.632° | 54.017° | -9.6068 h | Bloqueado: horizonte y H |
| 28/11/2026 04:00 | 10° | 20.609° | 296.692° | +4.4315 h | Bloqueado: H |
| 27/11/2026 21:00 | 50° | 44.300° | 53.017° | -2.5877 h | Bloqueado: límite instrumental |

Son cálculos realizados con Astropy, no mediciones de un telescopio. Pueden variar ligeramente con versiones de las tablas IERS. Los nombres de los casos son etiquetas; la verificación independiente con Stellarium corresponde a la fase de validación.

Para regenerar el CSV de referencia (actualiza el archivo):

~~~powershell
.\.venv\Scripts\python.exe demo_astro.py --guardar
~~~

## 6. Probar otros objetivos en el intérprete de Python

En PowerShell abrir Python:

~~~powershell
.\.venv\Scripts\python.exe
~~~

En el prompt `>>>` de Python, ejecutar:

~~~python
from datetime import date, time
from astro import calculate, local_to_utc, validate

utc = local_to_utc(date(2026, 11, 27), time(21, 0), "America/Guayaquil")
result = calculate(-1.67, -78.65, 2750, utc, 56.75, 24.12)
print(utc)
print(result)
print(validate(result, 10, 85))
exit()
~~~

La lista vacía `[]` significa que el objetivo está permitido. Prueba ahora otras horas o un límite inferior de 50°. Los estados cambian, pero las coordenadas ICRS de un objetivo fijo permanecen iguales.

## 7. Explicación científica

- **Entrada:** latitud, longitud (este positiva), altura del observador, momento UTC, ascensión recta y declinación ICRS expresadas en grados.
- **Tiempo:** `local_to_utc` transforma la zona horaria y controla horas ambiguas o inexistentes.
- **AltAz:** transforma las coordenadas al plano horizontal local. Altitud positiva = sobre el horizonte; azimut 0° norte, 90° este, 180° sur, 270° oeste. Se supone presión cero, sin refracción.
- **HADec:** calcula el ángulo horario topocéntrico en horas, negativo hacia el este y positivo hacia el oeste. LST se presenta como tiempo sidéreo local aparente. La RA ICRS del catálogo no debe restarse directamente de LST aparente para un cálculo preciso: deben ser de marcos coherentes.
- **Geometría ideal:** H = LST - RA aparente (formulación ideal coherente de equinoccio). 1 h = 15°. sin(h) = sin(phi) sin(delta) + cos(phi) cos(delta) cos(H). `ideal_altaz` utiliza esta relación y atan2 para comprobar los casos ideales. En el cenit y nadir el azimut no está definido.
- **Límite horario:** |H| <= 4 h, es decir 60° medidos en coordenadas horarias. El ángulo se reduce al intervalo [-12,12). Los límites se comprueban sin redondear. |H|=4 h se permite si las otras restricciones se cumplen.
- **Límites de altura:** se distingue horizonte (0°), mínimo instrumental configurable y máximo instrumental configurable. Son restricciones idealizadas; no simulan obstáculos, cables ni colisiones reales.
- **Supuestos:** objeto fijo, sin movimiento propio o paralaje estelar, horizonte geométrico plano, sin refracción. Altura de observador usada como aproximación de altura elipsoidal. No modela oscuridad, clima, Sol, obstrucciones ni límites físicos reales. Las advertencias IERS importan para fechas alejadas; no se garantiza precisión para cualquier época.

## 8. Contrato con C, D y E

No cambiar los nombres de funciones ni de columnas:

~~~python
calculate(lat, lon, height_m, utc, ra_deg, dec_deg)
# -> {"alt_deg": float, "az_deg": float, "ha_h": float, "lst_h": float}

validate(result, min_alt, max_alt, max_ha=4)
# -> lista de mensajes; lista vacía = permitido

local_to_utc(day, clock, zone_name)
# -> datetime con zona UTC (opcional para la interfaz)
~~~

Entradas inválidas generan ValueError. D debe capturar esas excepciones, mostrar un mensaje y no habilitar movimiento. C recibe alt_deg y az_deg, pero solo ejecuta su trayectoria después de la validación del objetivo y de su propio check_path. E utilizará `docs/casos_motor_A.csv` para reproducir los casos y compararlos con Stellarium, con igual instante, ubicación, dirección ICRS y modelo sin refracción. Evitar pretender que una fuente puntual del catálogo coincide exactamente con el centro aproximado de M45.

## 9. Guardar avances en Git

Cuando las pruebas de tu computadora pasen:

~~~powershell
git status
git add astro.py demo_astro.py tests/test_astro.py docs/casos_motor_A.csv README_Parte_A.md
git commit -m "Implementa y prueba el motor astronomico"
git push -u origin feature/astro
~~~

Abrir un pull request hacia main para revisión de E. No incluir .venv, __pycache__, .pytest_cache ni credenciales.

## 10. Validación efectuada y fuentes

Se ejecutaron **39 pruebas**, todas exitosas, en Python 3.12 con Astropy 7.2.4 y las tablas IERS disponibles el 23/11/2026. Se validaron conversión de zona horaria, casos geométricos, normalización RA, restricciones y resultados de demostración. No se ejecutó Windows ni una comparación independiente en Stellarium aquí; esos pasos deben realizarse durante el hackathon.

- [Documentación oficial de HADec](https://docs.astropy.org/en/stable/api/astropy.coordinates.HADec.html)
- [Documentación oficial de AltAz](https://docs.astropy.org/en/stable/api/astropy.coordinates.AltAz.html)
- [Astropy IERS: trabajo offline](https://docs.astropy.org/en/stable/utils/iers.html)
- [Astropy Time](https://docs.astropy.org/en/stable/api/astropy.time.Time.html)

Código pensado para integrarse en el repositorio de código abierto del equipo según la licencia y las reglas acordadas.
