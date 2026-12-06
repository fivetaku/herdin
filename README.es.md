[English](README.md) | [한국어](README.ko.md) | [中文](README.zh.md) | [日本語](README.ja.md) | Español

# herdin (허더인)

<p align="center">
  <img src="assets/herdin-hero-01.png" alt="herdin" width="320">
</p>

> **Reúne en un solo lugar tus sesiones de programación con IA dispersas y sigue trabajando donde lo dejaste.**

Si usas Claude Code en la terminal, Codex en otra ventana y alguna sesión más en la app de Paseo, tus sesiones acaban repartidas entre varios entornos. Y aunque quieras juntarlas en una app como Ovis o Herdr, tienes que ir a la carpeta de cada sesión y teclear a mano `--resume <id larguísimo>`. `herdin` se encarga de eso por ti. Con decir "mándame esta sesión a Ovis", la conversación actual aparece como una pestaña en Ovis; y si dices "pasa mis sesiones a Ovis", te muestra una tabla con las sesiones recientes y mueve de una vez solo las que elijas.

[Inicio rápido](#inicio-rápido) • [Por qué herdin](#por-qué-herdin) • [Cómo funciona](#cómo-funciona) • [Funciones](#funciones) • [Comandos](#comandos) • [Cosas que conviene saber](#cosas-que-conviene-saber) • [Requisitos](#requisitos)

---

## Inicio rápido

### 1. Añadir el marketplace

```
/plugin marketplace add https://github.com/fivetaku/gptaku_plugins.git
```

### 2. Instalar

```
/plugin install herdin
```

### 3. Reiniciar Claude Code

(Los nuevos comandos y el panel solo se registran tras reiniciar.)

### 4. Mover

```
/herdin here
```

También puedes pedirlo con tus palabras:

- "Mándame esta sesión a Ovis"
- "Quiero seguir con lo que estaba haciendo en la app de Herdr"
- "Pasa a Ovis las sesiones de la última semana"
- "Trae a herdr las sesiones en curso, con Ghostty"

(Ejemplos en coreano, como referencia: "이 세션 오비스로 보내줘", "지금 하던 거 Herdr 앱에서 이어서 할래", "최근 1주 세션들 오비스로 옮겨줘", "진행 중인 세션 herdr로 가져와, Ghostty로")

La primera vez te pregunta a dónde mover (app Ovis, app Herdr o terminal), recuerda tu respuesta y no vuelve a preguntar.

---

## Por qué herdin

**Deja intacto el original de la sesión.** No copia ni traslada el historial de la conversación. Solo crea, en el destino, una pestaña en la carpeta de esa sesión y escribe el comando de reanudación de cada herramienta (`claude --resume`, `codex resume`, etc.). La sesión original no se apaga ni se borra.

**Sirve para una sesión o para varias.** `herdin:here` mueve solo la sesión que estás usando ahora, y `herdin:all` reúne las sesiones de un periodo para que elijas.

**La IA no decide por ti.** La IA no escoge qué sesión está terminada ni cuál es importante. Solo muestra los hechos que constan en el registro (última actividad, si sigue en ejecución, si está fijada) y eres tú quien marca qué mover. Únicamente se excluye, indicando el motivo, lo que se descarta de forma mecánica: ejecuciones programadas, subagentes y sesiones ya movidas.

**Evita que la misma conversación corra en dos sitios.** Por defecto solo "deja el comando escrito": la pestaña queda con el comando de reanudación en espera y no arranca hasta que cierres la sesión original y pulses Enter. Una sesión ya movida se registra, y si intentas moverla otra vez se bloquea con "ya movida".

---

## Cómo funciona

```
Registros de sesiones de varios entornos (Claude Code · Codex · Paseo · OMO · Grok · agy)
        ↓  solo lectura
Sesiones candidatas (carpeta · título · última actividad · en ejecución o no)
        ↓  here: la sesión actual  /  all: elegir periodo → marcar en el panel o en la tabla
Elegir destino (app Ovis · app Herdr · terminal herdr + Ghostty/Terminal)
        ↓
Un espacio de trabajo por carpeta, una pestaña por sesión → se escribe el comando de reanudación
```

| Destino | Cómo se abre |
|---|---|
| App Ovis | Crea el espacio de trabajo y las pestañas con la API local de la app y escribe el comando |
| App Herdr | Crea el espacio (space) y las pestañas con `herdr-app`. Cada pestaña muestra el comando y una pantalla de espera hasta que pulses Enter |
| Terminal (herdr) | Crea el espacio de trabajo y las pestañas en la sesión de herdr. Si herdr está apagado, lo abre primero en una ventana de la terminal elegida (Ghostty o Terminal) y luego mueve las sesiones |

---

## Funciones

| Función | Descripción |
|---|---|
| Mover la sesión actual | `herdin:here` averigua por sí mismo el id de la sesión actual (con exactitud en Claude Code y Paseo; en Codex, OMO, Grok y agy lo deduce de la sesión más reciente de esta carpeta y te pide confirmación) |
| Elegir y mover varias sesiones | `herdin:all` muestra en el panel derecho, todas marcadas, las sesiones del periodo que elijas (últimos 3 días, 1 semana, 2 semanas o todas); solo tienes que desmarcar las que no quieras. Donde no se puede dibujar el panel, se confirma con una tabla (.md) |
| Sesiones de 6 herramientas | Claude Code, Codex, Paseo, OMO, Grok y agy (Antigravity CLI) |
| Recordar tus elecciones | Guarda el destino, la app de terminal y el modo de apertura para no volver a preguntar |
| Cambiar el comando de reanudación | Puedes modificar la plantilla de comando de cada herramienta, por ejemplo `commands.claude='claude --dangerously-skip-permissions --resume {id}'` |
| Evitar duplicados | Si la pestaña ya está realmente abierta en el destino, no la vuelve a abrir; si cierras la pestaña, la sesión vuelve a ser candidata en la próxima limpieza |

---

## Comandos

| Comando | Qué hace |
|---|---|
| `/herdin here` | Mueve solo la sesión actual |
| `/herdin` o `/herdin all` | Elige entre las sesiones recientes y las mueve de una vez |
| `/herdin config` | Muestra y cambia los valores por defecto guardados |

### Activación por lenguaje natural

- "Mándame esta sesión a Ovis", "Sigue con lo que estaba haciendo en la app de Herdr" → `herdin:here`
- "Pasa mis sesiones a Ovis", "Lleva mis sesiones de Paseo a la app de Herdr", "Trae a herdr las sesiones en curso" → `herdin:all`

(Ejemplos en coreano, como referencia: "이 세션 오비스로 보내줘", "지금 하던 거 Herdr 앱에서 이어서" → `herdin:here`; "세션들 오비스로 옮겨줘", "paseo 세션들 Herdr 앱으로", "진행 중인 세션 herdr로 가져와" → `herdin:all`)

---

## Cosas que conviene saber

- Si después de mover vuelves a abrir la sesión en su lugar original (terminal o Paseo), la misma conversación corre a la vez en dos sitios. Tras mover, cierra el lado original.
- No reinicia las apps Ovis y Herdr ni herdr si ya están encendidas. Si una app está apagada, te pide que la enciendas. Solo las sesiones de herdr apagadas se vuelven a abrir en la app de terminal elegida.
- El registro de lo movido está en `~/.config/herdin/placed.json` y los valores por defecto en `~/.config/herdin/config.json`. Si borras el archivo de registro, se pierde la prevención de duplicados.
- Es posible que Codex, OMO, Grok y agy no tengan una variable de entorno que indique el id de la sesión actual; cuando `herdin:here` lo deduce de la sesión más reciente de esta carpeta, primero te pregunta si es la correcta.

---

## Requisitos

- CLI de [Claude Code](https://docs.anthropic.com/claude-code) (el panel aparece en las compilaciones que admiten mods)
- macOS, Python 3.9 o superior
- Al menos un destino: la app [Ovis](https://github.com/devswha/ovis), la app [Herdr](https://herdr.dev) o [herdr](https://herdr.dev)

---

## Licencia

MIT — consulta [LICENSE](LICENSE) y [DISCLAIMER.md](DISCLAIMER.md).

---

<div align="center">

**La sesión sigue igual, solo cambia de sitio.**

</div>
