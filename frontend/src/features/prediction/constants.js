export const PREDICTION_DEFAULTS = {
	negocio: "venda",
	area: "",
	quartos: "",
	banheiros: "",
	vagas: "",
	tipo: "apartamento",
	bairro: "",
};

export const NEGOCIO_OPTIONS = [
	{ value: "venda", label: "Venda" },
	{ value: "aluguel", label: "Aluguel" },
];

// Kitnet e flat na venda, sobrado e cobertura no aluguel ficam de fora: poucos anúncios para um
// efeito confiável (docs/estudo-tipo-imovel.md). O Worker recusa os mesmos
// (TIPOS_POR_NEGOCIO em deploy/worker/src/handler.js).
export const TIPO_OPTIONS = [
	{
		value: "apartamento",
		label: "Apartamento",
		negocios: ["venda", "aluguel"],
	},
	{ value: "casa", label: "Casa", negocios: ["venda", "aluguel"] },
	{
		value: "casa de condomínio",
		label: "Casa de condomínio",
		negocios: ["venda", "aluguel"],
	},
	{ value: "sobrado", label: "Sobrado", negocios: ["venda"] },
	{ value: "cobertura", label: "Cobertura", negocios: ["venda"] },
	{ value: "kitnet", label: "Kitnet", negocios: ["aluguel"] },
	{ value: "flat", label: "Flat", negocios: ["aluguel"] },
];

export const tiposDoNegocio = (negocio) =>
	TIPO_OPTIONS.filter((t) => t.negocios.includes(negocio));
