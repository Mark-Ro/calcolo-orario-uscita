# Calcolo orario di uscita

Applicazione desktop per Windows che calcola l'orario di uscita dopo otto ore effettive di lavoro, escludendo una pausa pranzo configurabile.

## Funzionalità

- selezione degli orari tramite tendine;
- pausa pranzo predefinita dalle 13:00 alle 13:45;
- salvataggio automatico dell'ultimo intervallo di pausa utilizzato;
- gestione delle uscite nel giorno successivo;
- interfaccia grafica compatta realizzata con Tkinter;
- versione eseguibile per Windows disponibile nella sezione Releases.

## Requisiti

- Python 3.10 o successivo;
- Tkinter, normalmente incluso nell'installazione di Python per Windows.

## Avvio dai sorgenti

```powershell
python .\calcolo_uscita.py
```

## Test

```powershell
python -m unittest discover -s tests -v
```

## Creazione dell'eseguibile

Installare PyInstaller:

```powershell
python -m pip install pyinstaller
```

Poi eseguire:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\build_exe.ps1
```

L'eseguibile verrà creato nella cartella `dist`.

## Impostazioni

L'applicazione salva esclusivamente gli orari della pausa pranzo nel file:

```text
%LOCALAPPDATA%\CalcoloUscita\settings.json
```

L'orario di ingresso non viene memorizzato.

## Autore

Realizzato da Marco Romano.

## Licenza

Distribuito con licenza MIT. Vedere il file [LICENSE](LICENSE).
