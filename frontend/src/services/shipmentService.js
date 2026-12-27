import api from "./api";

const shipmentService = {
  getShipments: async (page = 1, pageSize = 50, filters = {}) => {
    const response = await api.get("/shipments/", {
      params: {
        page,
        page_size: pageSize,
        ...filters,
      },
    });

    return response.data;
  },

  getShipmentByAwb: async (awb) => {
    const response = await api.get(
      `/shipments/${encodeURIComponent(awb)}`
    );

    return response.data;
  },

    getShipmentTimeline: async (awb) => {
    const response = await api.get(
      `/shipments/${encodeURIComponent(awb)}/timeline`
    );

    return response.data;
  },

  getShipmentById: async (shipmentId) => {
    const response = await api.get(`/shipments/id/${shipmentId}`);
    return response.data;
  },
};

export default shipmentService;
