.PHONY: real sample dashboard test

real:        ## download the real CMS files and rebuild everything
	python src/download_cms_data.py
	python src/run_analysis.py
	python src/write_report.py

sample:      ## offline: simulated data in the CMS layout
	python src/generate_sample_data.py
	python src/run_analysis.py
	python src/write_report.py

dashboard:
	streamlit run app/dashboard.py

test:
	pytest -q
