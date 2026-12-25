# Haushalt Köln – lokale Befehle. Alles läuft über uv.
.PHONY: help setup fetch build update app site test clean

# Editable-Installationen werden unter macOS teils als "hidden" markiert und dann ignoriert;
# mit src im Pfad läuft das Paket unabhängig davon.
export PYTHONPATH := src
UV := uv run --frozen

help: ## Diese Hilfe
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-7s %s\n", $$1, $$2}'

setup: ## Abhängigkeiten installieren
	uv sync --frozen

fetch: ## Haushalts-CSVs der Stadt nach .cache/ laden
	$(UV) haushalt fetch

build: ## Rohdaten zu den Tabellen in data/ aufbereiten
	$(UV) haushalt build

update: fetch build ## Beides nacheinander

app: ## Streamlit-App lokal starten: http://localhost:8501
	$(UV) streamlit run streamlit_app.py

site: ## GitHub-Pages-Fassung (stlite) lokal ansehen: http://localhost:8000
	rm -rf dist/site && mkdir -p dist/site/data
	cp -R site/. streamlit_app.py dist/site/
	for f in data/*.csv; do gzip -9 -n -c "$$f" > "dist/site/$$f.gz"; done
	python3 -m http.server 8000 -d dist/site

test: ## Tests
	$(UV) pytest -q

clean: ## Caches und Build löschen
	rm -rf .pytest_cache dist **/__pycache__
