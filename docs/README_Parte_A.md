# STELLARIS — Parte A

El propósito de este módulo es calcular la posición de un objeto celeste
respecto a un observador y determinar si el telescopio puede apuntar hacia
él bajo las condiciones establecidas en el reto 11 de CoAfina 2026.

Para la visualización de los campos estelares se utilizarán datos del catálogo astronómico Gaia DR3. El motor astronómico recibe las coordenadas celestes en el sistema de referencia ICRS y calcula su posición respecto al observador mediante Astropy. La consulta y el procesamiento del catálogo se realizan en un módulo independiente.

## 1. Archivos del módulo

| Archivo | Descripción |
|---|---|
| `astro.py` | Cálculos astronómicos y validación de restricciones. |
| `demo_astro.py` | Ejemplos de observación desde Riobamba. |
| `tests/test_astro.py` | Pruebas automatizadas del motor. |
| `docs/casos_motor_A.csv` | Resultados numéricos de los casos de estudio. |
| `README_Parte_A.md` | Documentación del módulo. |

## 2. Configuración del entorno de trabajo

El proyecto utiliza Python 3.11 y Visual Studio Code.

Una vez clonado el repositorio, abrimos la carpeta `stellaris` en VS Code
y seleccionamos nuestra rama de trabajo:

~~~powershell
git switch A
~~~

Para comprobar que estamos en la rama correcta y verificar la versión
de Python, ejecutamos:

~~~powershell
git status
py -3.11 --version
~~~

## 3. Entorno virtual y librerías

Creamos un entorno virtual para mantener las dependencias del proyecto
separadas de las demás instalaciones de Python:

~~~powershell
py -3.11 -m venv .venv
~~~

Instalamos las librerías necesarias para el motor astronómico:

~~~powershell
.\.venv\Scripts\python.exe -m pip install astropy==7.2.4 astropy-iers-data pytest tzdata
~~~

Cada librería cumple una función específica:

| Librería | Función |
|---|---|
| Astropy | Transformaciones de coordenadas y cálculos astronómicos. |
| Astropy IERS Data | Datos de orientación y rotación terrestre. |
| pytest | Ejecución de pruebas automatizadas. |
| tzdata | Manejo de zonas horarias, especialmente en Windows. |

Para comprobar que las dependencias se instalaron correctamente:

~~~powershell
.\.venv\Scripts\python.exe -m pip check
~~~

En Visual Studio Code seleccionamos el intérprete del entorno virtual
mediante `Ctrl + Shift + P`, buscamos `Python: Select Interpreter`
y elegimos `.venv\Scripts\python.exe`.

El archivo definitivo `requirements.txt` se generará durante la
integración de todos los módulos.

## 4. Estructura del módulo

Los archivos correspondientes a esta parte se organizan de la
siguiente manera:

~~~
stellaris/
├── .venv/
├── astro.py
├── demo_astro.py
├── README_Parte_A.md
├── tests/
│   └── test_astro.py
└── docs/
    └── casos_motor_A.csv
~~~

## 5. Ejecución y casos de estudio

Para ejecutar una demostración del motor:

~~~powershell
.\.venv\Scripts\python.exe demo_astro.py
~~~

Como caso de estudio se seleccionó una dirección aproximada al centro
del cúmulo estelar de las Pléyades (M45), tomando Riobamba, Ecuador,
como ubicación del observador.

### Parámetros iniciales

| Parámetro | Valor |
|---|---:|
| Latitud | -1.67° |
| Longitud | -78.65° |
| Altura del observador | 2750 m |
| Ascensión recta | 56.75° |
| Declinación | 24.12° |
| Zona horaria | America/Guayaquil |
| Altitud máxima instrumental | 85° |
| Ángulo horario máximo | ±4 h |

Se consideraron diferentes horas de observación y restricciones
instrumentales para comprobar el comportamiento del simulador.

### Resultados

| Fecha y hora local | Altitud mínima | Altitud | Azimut | H | Estado |
|---|---:|---:|---:|---:|---|
| 27/11/2026 21:00 | 10° | 44.300° | 53.017° | -2.5877 h | Permitido |
| 27/11/2026 14:00 | 10° | -48.632° | 54.017° | -9.6068 h | Bloqueado por horizonte y H |
| 28/11/2026 04:00 | 10° | 20.609° | 296.692° | +4.4315 h | Bloqueado por H |
| 27/11/2026 21:00 | 50° | 44.300° | 53.017° | -2.5877 h | Bloqueado por límite instrumental |

Estos resultados corresponden a cálculos realizados con Astropy,
no a mediciones experimentales de un telescopio.

El tercer caso permite comprobar que un objeto puede encontrarse
sobre el horizonte y, aun así, quedar fuera del rango operativo
debido a su ángulo horario.

Los resultados pueden exportarse a un archivo CSV mediante:

~~~powershell
.\.venv\Scripts\python.exe demo_astro.py --guardar
~~~

## 6. Evaluación de otros objetivos

El motor permite modificar la ubicación del observador, las coordenadas
celestes y el momento de observación.

Por ejemplo:

~~~python
from datetime import date, time
from astro import calculate, local_to_utc, validate

utc = local_to_utc(
    date(2026, 11, 27),
    time(21, 0),
    "America/Guayaquil"
)

result = calculate(
    -1.67, -78.65, 2750,
    utc, 56.75, 24.12
)

print(utc)
print(result)
print(validate(result, 10, 85))
~~~

La función `calculate()` devuelve la posición calculada del objeto,
mientras que `validate()` comprueba las restricciones de observación.

Si la lista de errores está vacía (`[]`), el apuntamiento está permitido.
En caso contrario, se muestran los motivos por los que fue bloqueado.

## 7. Fundamento físico

### Sistemas de coordenadas

Para determinar la posición de un objeto astronómico respecto al
observador, se transforman sus coordenadas ecuatoriales a coordenadas
horizontales.

Las coordenadas ecuatoriales están dadas por la ascensión recta (RA)
y la declinación (Dec). Las coordenadas horizontales corresponden
a la altitud y al azimut.

La altitud indica la separación angular respecto al horizonte,
mientras que el azimut determina la dirección horizontal, medida
desde el norte hacia el este.

### Ángulo horario

El ángulo horario describe la posición del objeto respecto al
meridiano local.

En un sistema de referencia coherente se expresa como:

$$H = LST - \alpha$$

Donde `LST` es el tiempo sidéreo local aparente y $\alpha$ es la
ascensión recta aparente del objeto.

Un ángulo horario negativo indica que el objeto se encuentra al este
del meridiano, mientras que un valor positivo indica que se encuentra
al oeste.

En el simulador se utiliza el marco `HADec` de Astropy para evitar
inconsistencias entre los sistemas de referencia astronómicos.

### Transformación de coordenadas

La relación entre la altitud, la latitud, la declinación y el ángulo
horario está dada por:

$$
\sin h =
\sin\varphi\sin\delta +
\cos\varphi\cos\delta\cos H
$$

Donde:

- $h$: altitud angular del objeto.
- $\varphi$: latitud del observador.
- $\delta$: declinación.
- $H$: ángulo horario.

La función `ideal_altaz()` permite comprobar esta relación mediante
casos analíticos de geometría esférica.

### Restricciones de observación

El módulo considera tres condiciones principales:

- El objetivo debe encontrarse sobre el horizonte o en él.
- Su altitud debe estar dentro de los límites instrumentales.
- El valor absoluto del ángulo horario no debe superar las cuatro horas.

$$|H| \leq 4\,h$$

Este límite equivale a 60° y corresponde a la restricción definida
para el reto.

Las validaciones se realizan sin redondear los valores calculados.

### Consideraciones del modelo

Para esta primera versión se considera un objeto celeste fijo,
sin movimiento propio ni paralaje estelar. Además, se utiliza
un horizonte geométrico plano y se desprecia la refracción atmosférica.

Las restricciones instrumentales son idealizadas, por lo que no
representan obstáculos físicos, colisiones, cables ni características
mecánicas de un telescopio específico.

## 8. Integración con los demás módulos

Para mantener la compatibilidad con las otras partes del proyecto,
se establecieron las siguientes funciones:

~~~python
calculate(lat, lon, height_m, utc, ra_deg, dec_deg)
~~~

Devuelve un diccionario con:

| Variable | Descripción | Unidad |
|---|---|---|
| `alt_deg` | Altitud angular | grados |
| `az_deg` | Azimut | grados |
| `ha_h` | Ángulo horario | horas |
| `lst_h` | Tiempo sidéreo local aparente | horas |

~~~python
validate(result, min_alt, max_alt, max_ha=4)
~~~

Devuelve una lista con los motivos por los que el apuntamiento
no está permitido.

~~~python
local_to_utc(day, clock, zone_name)
~~~

Convierte la fecha y hora local del observador a UTC.

Los resultados del motor astronómico serán utilizados por el módulo
de trayectoria y visualización, así como por la interfaz gráfica
para generar las alertas correspondientes.

Las entradas inválidas generan una excepción `ValueError`, que
deberá ser gestionada por la interfaz.

## 9. Pruebas y validación

Para ejecutar las pruebas automatizadas:

~~~powershell
.\.venv\Scripts\python.exe -m pytest tests/test_astro.py -q
~~~

Se evaluaron 39 casos relacionados con:

- Conversión de zonas horarias.
- Transformaciones de coordenadas.
- Geometría esférica.
- Normalización de la ascensión recta.
- Restricciones instrumentales.
- Ángulo horario.
- Entradas inválidas.
- Casos de observación permitidos y bloqueados.

Las 39 pruebas fueron superadas correctamente.

La ejecución se verificó en Windows utilizando Python 3.11.9
y Astropy 7.2.4, obteniendo:

~~~
39 passed in 1.41s
~~~

Como parte de la validación científica del proyecto, los resultados
deberán compararse también con Stellarium utilizando las mismas
coordenadas, ubicación y fecha de observación.

## 10. Referencias

- [Astropy: HADec](https://docs.astropy.org/en/stable/api/astropy.coordinates.HADec.html)
- [Astropy: AltAz](https://docs.astropy.org/en/stable/api/astropy.coordinates.AltAz.html)
- [Astropy: IERS Data Access](https://docs.astropy.org/en/stable/utils/iers.html)
- [Astropy: Time](https://docs.astropy.org/en/stable/api/astropy.time.Time.html)

---

STELLARIS | Hackathon Latinoamericano de Datos Abiertos — CoAfina 2026
