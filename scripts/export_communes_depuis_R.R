# À COLLER À LA FIN de analyse_carbone_sicoval.R (objets com, noms_communes, evol en mémoire)
# Produit la couche des communes dont la carte web a besoin (le gpkg AUc n'a pas les communes).
library(sf); library(dplyr)

communes_web <- com |>
  left_join(noms_communes, by = "INSEE_COM") |>
  left_join(evol |> select(INSEE_COM, stock_tC_2022, delta_tC, delta_tCO2e), by = "INSEE_COM") |>
  st_transform(4326)

st_write(communes_web, file.path(DOSSIER_SORTIE, "communes_sicoval.gpkg"),
         layer = "communes_sicoval", delete_dsn = TRUE, quiet = TRUE)
