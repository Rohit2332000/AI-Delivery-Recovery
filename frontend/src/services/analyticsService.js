import api from "./api";

const analyticsService = {
  getDashboardAnalytics: async (startDate, endDate) => {
    const params = {};

    if (startDate) params.start_date = startDate;
    if (endDate) params.end_date = endDate;

    const response = await api.get("/analytics/dashboard", { params });
    return response.data;
  },
};

export default analyticsService;
