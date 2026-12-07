// Read only. Run on the loaded Virtual Embryo Challenge Community resources page.
JSON.stringify([...document.querySelectorAll("h2")].flatMap(heading => {
  const status = heading.id === "accepted" ? "accepted"
    : heading.textContent.trim().startsWith("Filed,") ? "pending" : null;
  if (!status) return [];
  const rows = [];
  for (let row = heading.nextElementSibling; row && row.tagName !== "H2"; row = row.nextElementSibling) {
    const link = row.querySelector("a[target=_blank]");
    if (link) rows.push({
      url: link.href,
      status,
      filed: row.innerText.match(/ · filed (\w{3} \d{1,2}, \d{4})/)?.[1] ?? null,
    });
  }
  return rows;
}));
