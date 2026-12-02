.PHONY: test run
test:
	python -m pytest tests/ -v
run:
	python src/translator.py -i config1.txt
