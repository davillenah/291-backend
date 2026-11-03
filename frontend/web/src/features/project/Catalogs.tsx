import { useState } from "react";
import { CatalogSwitches, Key, useI18n } from "@epc/ui";

type Sub = "layers" | "solutions" | "luminaires" | "receptacles";

/** The catalogs of this project: the organization's (DXF layers, standard solutions, luminaires, outlets), which the project can only turn on or off. They are set in the organization's data. */
export default function Catalogs({ client, code }: { client: string; code: string }) {
  const { t } = useI18n();
  const [sub, setSub] = useState<Sub>("layers");
  const base = `/projects/${client}/${code}`;
  return (
    <>
      <p className="help">{t("catalogs.project.help")}</p>
      <div className="subtabs" role="tablist">
        {(["layers", "solutions", "luminaires", "receptacles"] as Sub[]).map((x) => (
          <button key={x} role="tab" aria-selected={sub === x} className={sub === x ? "on" : ""} onClick={() => setSub(x)}>{t(`catalogs.tab.${x}` as Key)}</button>
        ))}
      </div>
      {sub === "layers" && <CatalogSwitches kind="layers" path={`${base}/drawing-layers`} />}
      {sub === "solutions" && <CatalogSwitches kind="solutions" path={`${base}/standard-solutions`} />}
      {sub === "luminaires" && <CatalogSwitches kind="luminaires" path={`${base}/lighting/luminaires`} />}
      {sub === "receptacles" && <CatalogSwitches kind="receptacles" path={`${base}/receptacles/catalogue`} />}
    </>
  );
}
