const numero = (v: number, decimales: number) =>
  v.toLocaleString('es-ES', { minimumFractionDigits: decimales, maximumFractionDigits: decimales })

export const ha = (v: number) => `${numero(v, 4)} ha`
export const pct = (v: number) => `${numero(v, 2)} %`
export const m2 = (v: number) => `${numero(v, 0)} m²`

// Colores para distinguir parcelas en el mapa y en la tabla. Con 10 se
// repetían en Los Pinarejos (14 parcelas), así que uso 20. Si una finca
// tiene más, se repiten, pero la tabla y el tooltip ayudan a casarlas.
const PALETA = [
  '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
  '#8c564b', '#e377c2', '#17becf', '#bcbd22', '#7f7f7f',
  '#aec7e8', '#ffbb78', '#98df8a', '#ff9896', '#c5b0d5',
  '#c49c94', '#f7b6d2', '#9edae5', '#dbdb8d', '#393b79',
]
export const colorParcela = (i: number) => PALETA[i % PALETA.length]
