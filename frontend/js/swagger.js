SwaggerUIBundle({
  url: "/openapi.json",
  dom_id: "#swagger-ui",
  deepLinking: true,
  requestInterceptor: function (request) {
    request.headers["X-Food-Bridge"] = "1";
    return request;
  }
});
