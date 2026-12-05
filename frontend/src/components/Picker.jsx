import { useEffect, useMemo, useRef, useState } from "react";

// Type-to-search dropdown. `options` are { id, label, sub }.
export default function Picker({ options, value, onChange, placeholder, ariaLabel }) {
  const selected = options.find((o) => o.id === value);
  const [text, setText] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const box = useRef(null);

  useEffect(() => {
    const close = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, []);

  const matches = useMemo(() => {
    const t = text.trim().toLowerCase();
    const list = t ? options.filter((o) => `${o.label} ${o.sub ?? ""}`.toLowerCase().includes(t)) : options;
    return list.slice(0, 50);
  }, [options, text]);

  function choose(o) {
    onChange(o.id);
    setText("");
    setOpen(false);
  }

  function onKeyDown(e) {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(a + 1, matches.length - 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(a - 1, 0));
    } else if (e.key === "Enter" && open && matches[active]) {
      e.preventDefault();
      choose(matches[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="picker" ref={box}>
      <input
        aria-label={ariaLabel}
        placeholder={selected ? selected.label : placeholder}
        className={selected ? "has-value" : ""}
        value={open ? text : selected?.label ?? ""}
        onFocus={() => { setOpen(true); setActive(0); }}
        onChange={(e) => { setText(e.target.value); setOpen(true); setActive(0); }}
        onKeyDown={onKeyDown}
      />
      {open && (
        <ul className="picker-menu" role="listbox">
          {matches.length === 0 && <li className="picker-empty">No matches</li>}
          {matches.map((o, i) => (
            <li
              key={o.id}
              role="option"
              aria-selected={o.id === value}
              className={i === active ? "active" : ""}
              onMouseDown={(e) => { e.preventDefault(); choose(o); }}
              onMouseEnter={() => setActive(i)}
            >
              <span>{o.label}</span>
              {o.sub && <small>{o.sub}</small>}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
