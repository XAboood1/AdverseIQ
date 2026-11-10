"use client";
import { useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  Handle,
  MiniMap,
  NodeProps,
  NodeTypes,
  Position,
} from "reactflow";
import "reactflow/dist/style.css";
import { TreeNode, TreeEdge } from "@/types";

function EvidenceNode({ data }: NodeProps<TreeNode["data"]>) {
  return (
    <div
      className="rounded-xl border bg-slate-900 p-4 w-64 shadow-xl"
      style={{ borderColor: data.color || "#475569" }}
    >
      <Handle type="target" position={Position.Top} />
      {data.support && (
        <div
          className="text-xs uppercase tracking-wide mb-2"
          style={{ color: data.color }}
        >
          {data.support.replaceAll("_", " ")}
        </div>
      )}
      <p className="text-sm text-slate-100 line-clamp-6">{data.label}</p>
      {data.evidence_ids && (
        <p className="text-xs text-slate-400 mt-2 line-clamp-2">
          {data.evidence_ids.join(", ")}
        </p>
      )}
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
}
export default function ReasoningTree({
  nodes,
  edges,
}: {
  nodes: TreeNode[];
  edges: TreeEdge[];
}) {
  // State preserves the registry identity through renders and Fast Refresh.
  const [nodeTypes] = useState<NodeTypes>(() => ({
    patientNode: EvidenceNode,
    hypothesisNode: EvidenceNode,
    mechanismNode: EvidenceNode,
  }));
  if (!nodes.length) return null;
  return (
    <div
      className="h-[520px] rounded-2xl border border-white/10 overflow-hidden bg-[#080e19]"
      aria-label="Hypothesis and evidence relationship diagram"
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        minZoom={0.15}
        maxZoom={1.5}
        nodesDraggable={false}
      >
        <Background color="#334155" gap={24} />
        <Controls />
        <MiniMap
          nodeColor={(node) => node.data.color || "#64748b"}
          maskColor="rgba(0,0,0,0.5)"
        />
      </ReactFlow>
    </div>
  );
}
