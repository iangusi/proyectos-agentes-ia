interface Props {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
}

export function Buscador({ value, onChange, placeholder }: Props) {
  return (
    <div className="buscador">
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder ?? "Buscar…"}
        aria-label={placeholder ?? "Buscar"}
      />
    </div>
  );
}
