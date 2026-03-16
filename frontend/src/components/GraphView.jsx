import { useEffect, useRef } from "react";
import * as d3 from "d3";

export default function GraphView({ graph }) {
  const svgRef = useRef(null);

  useEffect(() => {
    const width = 700;
    const height = 460;
    const svg = d3.select(svgRef.current);
    svg.selectAll("*").remove();

    const nodes = (graph.nodes || []).map((d) => ({ ...d }));
    const links = (graph.edges || []).map((d) => ({ ...d }));

    const simulation = d3
      .forceSimulation(nodes)
      .force("link", d3.forceLink(links).id((d) => d.id).distance(80))
      .force("charge", d3.forceManyBody().strength(-220))
      .force("center", d3.forceCenter(width / 2, height / 2));

    const link = svg
      .append("g")
      .attr("stroke", "#6a7b87")
      .selectAll("line")
      .data(links)
      .join("line")
      .attr("stroke-opacity", 0.7)
      .attr("stroke-width", 1.2);

    const node = svg
      .append("g")
      .attr("stroke", "#0e141b")
      .attr("stroke-width", 1)
      .selectAll("circle")
      .data(nodes)
      .join("circle")
      .attr("r", 7)
      .attr("fill", (d) => (d.type === "file" ? "#fdc886" : "#86cdfd"))
      .call(
        d3
          .drag()
          .on("start", (event) => {
            if (!event.active) simulation.alphaTarget(0.2).restart();
            event.subject.fx = event.subject.x;
            event.subject.fy = event.subject.y;
          })
          .on("drag", (event) => {
            event.subject.fx = event.x;
            event.subject.fy = event.y;
          })
          .on("end", (event) => {
            if (!event.active) simulation.alphaTarget(0);
            event.subject.fx = null;
            event.subject.fy = null;
          }),
      );

    node.append("title").text((d) => `${d.label || d.id} (${d.type || "node"})`);

    simulation.on("tick", () => {
      link
        .attr("x1", (d) => d.source.x)
        .attr("y1", (d) => d.source.y)
        .attr("x2", (d) => d.target.x)
        .attr("y2", (d) => d.target.y);

      node.attr("cx", (d) => d.x).attr("cy", (d) => d.y);
    });

    return () => simulation.stop();
  }, [graph]);

  return (
    <div>
      <h2>Graph View</h2>
      <svg ref={svgRef} width="100%" height="460" viewBox="0 0 700 460" />
    </div>
  );
}
