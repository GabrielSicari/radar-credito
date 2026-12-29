// Executa as medidas DAX do modelo fora do Power BI e compara com esperado.json.
// O pacote dax-sql le o TMDL e traduz cada consulta DAX para SQL; o DuckDB roda sobre os mesmos CSVs do relatorio.
// Uso: npm install && npm test
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DuckDBInstance } from '@duckdb/node-api';
import { createCompiler } from 'dax-sql';
import { tmdlToModel } from 'dax-sql/formats/tmdl.js';

const aqui = dirname(fileURLToPath(import.meta.url));
const definicao = join(aqui, '../RadarCredito.SemanticModel/definition');
const dados = join(aqui, '../dados');
const modelo = {};
for (const arq of readdirSync(definicao, { recursive: true })) {
  if (arq.endsWith('.tmdl')) modelo[arq] = readFileSync(join(definicao, arq), 'utf8');
}

const csv = nome => `read_csv('${join(dados, nome)}.csv', header = true)`;
const MESES = "['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez']";
// Estas tabelas nascem no Power Query, sem CSV proprio. A regra aqui e a mesma.
const geradas = {
  'Calendário': `select d::date "Data", year(d)::bigint "Ano", month(d)::bigint "Mês nº", ${MESES}[month(d)] "Mês",
      (year(d) * 100 + month(d))::bigint "Ano-mês nº", ${MESES}[month(d)] || '/' || year(d) "Ano-mês", last_day(d)::date "Fim do mês"
    from (select unnest(generate_series(date_trunc('year', min(mes)), date_trunc('year', max(mes)) + interval 1 year - interval 1 day,
      interval 1 day)) d from ${csv('fato_serie_oficial')})`,
  'Mês base': `select "Data", "Ano-mês" from "Calendário" where "Mês nº" = 12 and "Data" = "Fim do mês"
    and "Data" <= (select max(mes) from ${csv('fato_serie_oficial')})`,
  'Medidas': 'select null::varchar "Vazia" where false',
};

export async function abrir() {
  const con = await (await DuckDBInstance.create(':memory:')).connect();
  await con.run('set threads = 1');
  for (const nome of ['Calendário', 'Mês base', 'Medidas']) await con.run(`create table "${nome}" as ${geradas[nome]}`);
  for (const [arq, texto] of Object.entries(modelo)) {
    const fonte = /LerCsv\("(\w+)\.csv"/.exec(texto);
    if (arq.startsWith('tables') && fonte) {
      await con.run(`create table "${/^table (?:'([^']+)'|(\S+))/m.exec(texto).slice(1).find(Boolean)}" as from ${csv(fonte[1])}`);
    }
  }
  const dax = createCompiler(tmdlToModel(modelo), { tableSource: t => `"${t.name}"`, columnNames: 'dax' });
  return async consulta => (await con.runAndReadAll(dax.compile(consulta).sql)).getRowObjectsJS();
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const rodar = await abrir();
  const esperado = JSON.parse(readFileSync(join(aqui, 'esperado.json'), 'utf8'));
  let erros = 0;
  for (const { medida, contexto, filtro, valor } of esperado) {
    let obtido;
    if (typeof filtro === 'object') {
      // ALLSELECTED so faz sentido dentro de um visual, entao a consulta tem o formato que o Power BI usa.
      const linhas = await rodar(`EVALUATE SUMMARIZECOLUMNS(${Object.keys(filtro).join(', ')}, "v", [${medida}])`);
      const igual = l => Object.values(filtro).every((v, i) => Object.values(l)[i] === v);
      obtido = Number(Object.values(linhas.find(igual)).at(-1));
    } else {
      const conta = filtro ? `CALCULATE([${medida}], ${filtro})` : `[${medida}]`;
      obtido = Number(Object.values((await rodar(`EVALUATE ROW("v", ${conta})`))[0])[0]);
    }
    // Tolerancia: os CSVs guardam reais inteiros e a origem tem centavos.
    const ok = Math.abs(obtido - valor) <= 1e-6 * Math.max(1, Math.abs(valor));
    erros += !ok;
    console.log(ok ? 'ok  ' : 'ERRO', `${medida} | ${contexto} | DAX ${obtido} | esperado ${valor}`);
  }
  console.log(`${esperado.length - erros} de ${esperado.length} medidas conferem`);
  process.exit(erros ? 1 : 0);
}
