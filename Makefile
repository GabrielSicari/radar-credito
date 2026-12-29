.PHONY: tudo dados modelo previsao painel testes
tudo: dados modelo previsao painel
dados:
	python src/baixar.py 2017 2026
	python src/carregar.py
modelo:
	cd dbt && DBT_PROFILES_DIR=. dbt build
	python src/conferir.py
previsao:
	python src/prever.py
painel:
	python src/exportar.py
testes:
	pytest -q
