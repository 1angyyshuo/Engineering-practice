import { Tree } from "antd";
import type { DataNode } from "antd/es/tree";
import { useState, useMemo } from "react";
import type { TreeNode } from "../types";

function toDataNode(n: TreeNode): DataNode {
  return {
    key: n.id,
    title: n.name + (n.meta?.comment ? `  · ${n.meta.comment}` : ""),
    children: n.children?.map(toDataNode),
    isLeaf: n.type === "table" || n.type === "view" ? false : !n.children?.length,
  };
}

export default function ObjectTree({
  root,
  onSelectTable,
}: {
  root: TreeNode | null;
  onSelectTable?: (name: string, schema?: string) => void;
}) {
  const [expanded, setExpanded] = useState<React.Key[]>([]);
  const data = useMemo(() => (root ? [toDataNode(root)] : []), [root]);
  return (
    <Tree
      treeData={data}
      expandedKeys={expanded}
      onExpand={(k) => setExpanded(k)}
      onSelect={(keys, info) => {
        const meta = (info.node as any)?.key;
        // keys encode the table name when leaf clicked
        if (onSelectTable && typeof meta === "string") {
          const tablePart = meta.split("table:")[1];
          if (tablePart) {
            const sch = meta.split("schema:")[1]?.split("|")[0];
            onSelectTable(tablePart, sch);
          }
        }
      }}
    />
  );
}
