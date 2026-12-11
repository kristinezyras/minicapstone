const $ = s => document.querySelector(s);
const $$ = s => document.querySelectorAll(s);
const peso = c => "₱ " + (c / 100).toLocaleString("en-PH");
const cart = [];

// Size / sugar / ice: one choice each
$$(".seg").forEach(seg => seg.querySelectorAll("button").forEach(b => b.onclick = () => {
  seg.querySelectorAll("button").forEach(x => x.classList.toggle("on", x === b));
}));
$$(".addon").forEach(b => b.onclick = () => b.classList.toggle("on"));
$("#takeout").onclick = e => {
  const on = e.target.classList.toggle("on");
  e.target.setAttribute("aria-pressed", on);
  $("#take_out").value = on ? "1" : "0";
  draw();   // the list shows "Take out" on every line while it is on
};

// Category filter: tap again to show everything
$$(".cats button").forEach(b => b.onclick = () => {
  const on = !b.classList.contains("on");
  $$(".cats button").forEach(x => x.classList.remove("on"));
  b.classList.toggle("on", on);
  let shown = 0;
  $$(".item").forEach(i => {
    i.hidden = on && i.dataset.cat !== b.dataset.cat;
    if (!i.hidden) shown++;
  });
  $("#no-items").hidden = shown > 0;
});

const choice = name => $(`.seg[data-opt=${name}] .on`).dataset.v;
let selected = null;   // the drink card being customized

function reset() {
  // every new drink starts from the default options
  $$(".seg").forEach(seg => seg.querySelectorAll("button").forEach((b, i) => b.classList.toggle("on", i === 0)));
  $$(".addon").forEach(a => a.classList.remove("on"));
}

function select(card) {
  selected = card;
  $$(".item").forEach(i => i.classList.toggle("selected", i === card));
  $("#custom").hidden = !card;
  $("#pick").hidden = !!card;
  $("#add").disabled = !card;   // Add to order needs a selected item
  if (!card) return;
  reset();
  $("#chosen").textContent = card.dataset.name;
  $("#drink-options").hidden = card.dataset.drink !== "1";
}

// Step 1: choose a drink
$$(".item").forEach(card => card.onclick = () => select(card));

// Step 2: customize, then add it to the order
$("#add").onclick = () => {
  const card = selected;
  if (!card) return;
  const drink = card.dataset.drink === "1";
  const addons = drink ? [...$$(".addon.on")] : [];
  cart.push({
    item: Number(card.dataset.id),
    name: card.dataset.name + (drink ? ` (${choice("size")})` : ""),
    detail: drink ? [choice("sugar") + "% sugar", choice("ice") + " ice", ...addons.map(a => a.dataset.name)].join(", ") : "",
    price: Number(card.dataset.price) + addons.reduce((s, a) => s + Number(a.dataset.price), 0),
    size: choice("size"), sugar: choice("sugar"), ice: choice("ice"),
    addons: addons.map(a => Number(a.dataset.id)),
  });
  select(null);
  draw();
};

function draw() {
  $("#lines").replaceChildren(...cart.map((line, i) => {
    const li = document.createElement("li");
    const text = document.createElement("div");
    text.textContent = line.name;
    const small = document.createElement("small");
    small.textContent = [line.detail, $("#takeout").classList.contains("on") ? "Take out" : ""].filter(Boolean).join(", ");
    text.append(small);
    const price = document.createElement("span");
    price.textContent = peso(line.price);
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "×";
    remove.setAttribute("aria-label", "Remove " + line.name);
    remove.onclick = () => { cart.splice(i, 1); draw(); };
    li.append(text, price, remove);
    return li;
  }));
  $("#total").textContent = peso(cart.reduce((s, l) => s + l.price, 0));
  $("#hint").hidden = cart.length > 0;
  $("#pay").disabled = cart.length === 0;
}

// Pay: send the whole order to Django (it saves it and puts it in the queue, then reloads an empty order)
$("#payform").onsubmit = e => {
  if (cart.length === 0) { e.preventDefault(); return; }
  $("#cart").value = JSON.stringify(cart);
  $("#pay").disabled = true;   // prevents paying twice
  $("#add").disabled = true;
};

draw();
window.addEventListener("pageshow", e => { if (e.persisted) location.reload(); });
