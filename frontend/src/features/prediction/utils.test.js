import { describe, expect, test } from "bun:test";

import { tiposDoNegocio } from "./constants";
import { aplicarMudanca, normalizePredictionPayload } from "./utils";

describe("normalizePredictionPayload", () => {
	const base = {
		area: "90.5",
		quartos: "3",
		banheiros: "2",
		tipo: "Casa",
		bairro: "fÁtima",
	};

	test("converte números, tipo e bairro", () => {
		expect(normalizePredictionPayload(base)).toEqual({
			negocio: "venda",
			area: 90.5,
			quartos: 3,
			banheiros: 2,
			vagas: null,
			tipo: "casa",
			bairro: "Fátima",
		});
	});

	test("vagas vazias viram null (não informadas); zero é informado", () => {
		expect(normalizePredictionPayload({ ...base, vagas: "" }).vagas).toBeNull();
		expect(normalizePredictionPayload({ ...base, vagas: "0" }).vagas).toBe(0);
	});

	test("negócio desconhecido cai em venda", () => {
		expect(normalizePredictionPayload({ ...base, negocio: "x" }).negocio).toBe(
			"venda",
		);
		expect(
			normalizePredictionPayload({ ...base, negocio: "aluguel" }).negocio,
		).toBe("aluguel");
	});
});

describe("tipos por negócio", () => {
	const valores = (negocio) => tiposDoNegocio(negocio).map((t) => t.value);

	test("venda sem kitnet e flat; aluguel sem sobrado e cobertura", () => {
		expect(valores("venda")).not.toContain("kitnet");
		expect(valores("venda")).not.toContain("flat");
		expect(valores("aluguel")).not.toContain("sobrado");
		expect(valores("aluguel")).not.toContain("cobertura");
		for (const n of ["venda", "aluguel"])
			expect(valores(n)).toContain("apartamento");
	});

	test("trocar de negócio volta para apartamento só se o tipo some", () => {
		const kitnet = { negocio: "aluguel", tipo: "kitnet" };
		expect(aplicarMudanca(kitnet, "negocio", "venda").tipo).toBe("apartamento");
		const casa = { negocio: "aluguel", tipo: "casa" };
		expect(aplicarMudanca(casa, "negocio", "venda").tipo).toBe("casa");
		expect(aplicarMudanca(casa, "area", "90")).toEqual({ ...casa, area: "90" });
	});
});
