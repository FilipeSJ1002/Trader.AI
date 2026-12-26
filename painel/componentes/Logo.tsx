// Um T que é um touro, em três peças separadas: os três motores da V10.
export const Logo = ({ altura }: { altura: number }) => (
  <img src="/emblema.svg" alt="" width={Math.round(altura * 468 / 456)} height={altura} />
);
