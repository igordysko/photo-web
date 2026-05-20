function displayGallery(galleryPath, lastPictureIndex) {
    var containerHtml = '';
    for (var i = 1; i <= lastPictureIndex; i++) {
        containerHtml = containerHtml.concat('<a href="images/' + galleryPath + '/big/img_' + i + '.jpg" data-lightbox="' + galleryPath + '"><img src="images/' + galleryPath + '/thumb/img_' + i + '.jpg"></img></a>');
    }
    var myGal = $('#mygallery');
    myGal.html(containerHtml);
    myGal.justifiedGallery({
        waitThumbnailsLoad: false,
        lastRow: 'hide'
    });
};