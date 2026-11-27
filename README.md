# 1. Clonar o repositório
git clone https://github.com/Andre-Nunes/vcd-tp2-docker.git
cd vcd-tp2-docker

# 2. Correr o cenário com paridade de recursos (2 vCPUs / 2048 MiB)
docker compose up --abort-on-container-exit --exit-code-from bench-limited bench-limited
docker compose down -v

# 3. Correr o cenário sem limites (para comparação de configurações Docker)
docker compose up --abort-on-container-exit --exit-code-from bench-unlimited bench-unlimited
docker compose down -v

# 4. Enviar os resultados brutos para o GitHub
git add results/
git commit -m "Resultados locais Docker no ASUS TUF A15"
git push