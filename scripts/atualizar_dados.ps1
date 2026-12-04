
# Atualiza os dados da ANEEL e publica no GitHub, se houver novidade.
# Roda pelo Agendador de Tarefas do Windows (veja o README): nos servidores do GitHub,
# em nuvem fora do Brasil, a conexao com o portal da ANEEL da timeout. Daqui do Brasil funciona.
#
# Para rodar na mao:  powershell -ExecutionPolicy Bypass -File scripts\atualizar_dados.ps1

# Erros de programas externos (git, python) sao conferidos pelo codigo de saida ($LASTEXITCODE),
# porque o git escreve mensagens normais na saida de erro e isso nao pode interromper o script.
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot -Parent)          # pasta do projeto
New-Item -ItemType Directory -Force -Path data | Out-Null
Start-Transcript -Path "data\atualizacao.log" -Append | Out-Null   # registro de cada execucao

function Executar($descricao, [scriptblock]$comando) {
    Write-Host "== $descricao"
    & $comando
    if ($LASTEXITCODE -ne 0) { throw "Falhou: $descricao" }
}

try {
    Write-Host "Inicio: $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    $python = ".\.venv\Scripts\python.exe"

    Executar "Traz o que mudou no GitHub" { git pull --rebase --autostash }
    Executar "Roda os testes" { & $python -m pytest -q }
    Executar "Roda o pipeline (baixa o arquivo novo da ANEEL)" { & $python -m tarifas run --forcar }

    git diff --quiet -- reports/dados
    if ($LASTEXITCODE -eq 0) {
        Write-Host "A ANEEL nao publicou dados novos. Nada a fazer."
        git checkout -- reports                          # descarta mudancas so de formatacao
    }
    else {
        $hoje = Get-Date -Format "yyyy-MM-dd"
        Executar "Grava os dados novos" { git add reports }
        Executar "Cria o commit" { git commit -m "Atualiza dados da ANEEL ($hoje)" }
        Executar "Envia para o GitHub" { git push }
        Write-Host "Dados novos publicados. O app no Streamlit se atualiza sozinho."
    }
}
finally {
    Write-Host "Fim: $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    Stop-Transcript | Out-Null
}
