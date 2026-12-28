# Horarios Renfe para Mi Tren

JSON ligeros con los horarios oficiales de Renfe que usa la aplicación Mi Tren
(Zoho Creator) para calcular retrasos de los trenes que el usuario da de alta.

## Ficheros
- `r1.json`, `r2.json`, `r4.json`: trenes y paradas de las líneas R1, R2 y R4 de
  Rodalies Barcelona, un día laborable tipo. Cada tren lleva su número, su
  recorrido y la lista de paradas con código de estación y hora programada.
- `ld_paradas.json`: catálogo de estaciones de AVE y Larga Distancia (código a
  nombre), para traducir las paradas del feed en directo de larga distancia.

## Formato
```json
{"linea":"R1","horario":"laborable 13-ene-2027","paradas":{"72305":"L'Hospitalet de Llobregat"},
 "trenes":{"25601":{"d":"L'Hospitalet de Llobregat - Maçanet-Massanes","p":[["72305","05:48"]]}}}
```

## Origen y regeneración
Datos abiertos de Renfe (GTFS): `fomento_transit.zip` para Cercanías y
`google_transit.zip` (Fichero_AV_LD) para AVE y Larga Distancia. Se regeneran
con `importar_gtfs.py` cuando Renfe publica horarios nuevos.
