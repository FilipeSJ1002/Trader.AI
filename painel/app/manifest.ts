import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Trader.AI", short_name: "Trader.AI", lang: "pt-BR", start_url: "/", display: "standalone",
    background_color: "#191919", theme_color: "#191919",
    icons: [
      { src: "/icone-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icone-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icone-cheio-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
