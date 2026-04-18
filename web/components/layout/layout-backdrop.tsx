export function LayoutBackdrop() {
  return (
    <div aria-hidden="true" className="grid-backdrop">
      <div className="grid-backdrop__checker grid-backdrop__checker--left" />
      <div className="grid-backdrop__checker grid-backdrop__checker--right" />
      <div className="grid-backdrop__content">
        <span className="grid-backdrop__line grid-backdrop__line--left" />
        <span className="grid-backdrop__line grid-backdrop__line--third" />
        <span className="grid-backdrop__line grid-backdrop__line--two-thirds" />
        <span className="grid-backdrop__line grid-backdrop__line--right" />
      </div>
    </div>
  );
}
