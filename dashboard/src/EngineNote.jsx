export default function EngineNote({ fake }) {
  if (!fake) return null;
  return (
    <p className="fake">
      <strong>Fake engine.</strong> The beam and targets below are made up, not a radar calculation. The controller is
      the real Verilog.
    </p>
  );
}
